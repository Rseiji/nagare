"""Copies Nagare into a configuration folder of Claude Code, such as ~/.claude.

What is copied does not need this repository anymore. The folder may have other things of
the user, so only Nagare's own files are replaced, and what the user changed is kept in a backup.
"""

import contextlib
import hashlib
import json
import os
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

PROGRAM = "nagare"
"""The folder, inside the one of Claude Code, with the command and the workflows."""

RECORD = f"{PROGRAM}/installed.json"
COMMAND_MARK = "{{nagare}}"

ASK_RULES = [
    f"{tool}(*{name}*answer*)"
    for tool in ("Bash", "PowerShell")
    for name in ("nagare ", "nagare.py")
]
"""Only the user decides, so Claude Code asks for a click before it records an answer."""


class InstallError(Exception):
    """The folder cannot receive Nagare as it is."""


@dataclass
class Report:
    written: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    backup: Path | None = None


def command_file(folder: Path) -> Path:
    return folder / PROGRAM / "scripts" / "nagare.py"


def install(source: Path, folder: Path, command: str, program: bool = True) -> Report:
    """Install or update. `command` is how a chat calls Nagare.

    Without `program`, only what the chat reads is copied, and `command` points elsewhere.
    """
    files = _skills(source, command) | (_program(source) if program else {})
    _refuse_links(folder, files)
    settings = _Settings(folder / "settings.json")
    before = _read_record(folder)
    report = Report()
    backup = folder / PROGRAM / "backups" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")

    def keep(name: str) -> None:
        """Save a file that is not the way the last installation left it."""
        path = folder / name
        if path.is_file() and _digest(path.read_bytes()) != before.get(name):
            (backup / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, backup / name)
            report.backup = backup

    for name, content in files.items():
        path = folder / name
        if path.is_file() and path.read_bytes() == content:
            continue
        keep(name)
        write(path, content)
        report.written.append(name)
    for name in sorted(before.keys() - files.keys()):
        if (folder / name).is_file():
            keep(name)
            (folder / name).unlink()
            _remove_empty(folder / name, folder)
            report.removed.append(name)
    if settings.add_rules():
        keep("settings.json")
        settings.save()
        report.written.append("settings.json")
    record = {name: _digest(content) for name, content in files.items()}
    write(folder / RECORD, (json.dumps(record, indent=2) + "\n").encode())
    return report


def _skills(source: Path, command: str) -> dict[str, bytes]:
    found = {}
    for path in sorted((source / "skills").rglob("*")):
        if path.is_file() and path.parent.name != "__pycache__":
            content = path.read_bytes()
            if path.name == "SKILL.md":
                content = content.replace(COMMAND_MARK.encode(), command.encode())
            found[path.relative_to(source).as_posix()] = content
    return found


def _program(source: Path) -> dict[str, bytes]:
    paths = [source / "scripts" / "nagare.py"]
    for name in ("adapters", "workflows"):
        paths += sorted((source / name).rglob("*.py"))
    paths += sorted((source / "agents").glob("*.json"))
    return {f"{PROGRAM}/{path.relative_to(source).as_posix()}": path.read_bytes() for path in paths}


def _refuse_links(folder: Path, files: dict[str, bytes]) -> None:
    """A link would make the script write in another place, such as another project."""
    tops = {"/".join(name.split("/")[:2]) for name in files if name.startswith("skills/")}
    for name in sorted({PROGRAM, *tops}):
        if (folder / name).is_symlink():
            raise InstallError(f"{folder / name} is a link. Remove it and install again.")


def _read_record(folder: Path) -> dict[str, str]:
    """What the last installation wrote. Only names that are ours are accepted."""
    try:
        record = json.loads((folder / RECORD).read_text(encoding="utf-8"))
        names = list(record.items())
    except FileNotFoundError:
        return {}
    except (ValueError, AttributeError) as error:
        raise InstallError(f"{folder / RECORD} is damaged. Delete it and install again.") from error
    return {
        name: digest
        for name, digest in names
        if name.startswith(("skills/nagare-", f"{PROGRAM}/")) and ".." not in name.split("/")
    }


class _Settings:
    """The user's settings. Everything that is already there stays."""

    def __init__(self, path: Path):
        self._path = path
        self._data: dict[str, Any] = {}
        if path.exists():
            try:
                self._data = json.loads(path.read_text(encoding="utf-8"))
            except ValueError as error:
                raise InstallError(f"{path} is not valid JSON. Fix it first: {error}") from error
        permissions = self._data.get("permissions", {}) if isinstance(self._data, dict) else None
        if not isinstance(permissions, dict) or not isinstance(permissions.get("ask", []), list):
            raise InstallError(f"{path} does not have the format of Claude Code. Nothing changed.")

    def add_rules(self) -> bool:
        rules = self._data.setdefault("permissions", {}).setdefault("ask", [])
        new = [rule for rule in ASK_RULES if rule not in rules]
        rules += new
        return bool(new)

    def save(self) -> None:
        text = json.dumps(self._data, indent=2, ensure_ascii=False) + "\n"
        write(self._path.resolve(), text.encode())


def write(path: Path, content: bytes) -> None:
    """Replace the file in one move, so a crash never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.nagare-tmp")
    temporary.write_bytes(content)
    if path.exists():
        # Folders of Windows may refuse this, and there the mode means nothing.
        with contextlib.suppress(PermissionError):
            shutil.copymode(path, temporary)
    os.replace(temporary, path)


def _remove_empty(path: Path, folder: Path) -> None:
    for parent in path.parents:
        if parent.parent == folder or any(parent.iterdir()):
            return
        parent.rmdir()


def _digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()
