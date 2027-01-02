"""Asks the user what is allowed in each service. Writes the settings and the hooks.

It only works in a real terminal, so an agent cannot answer in the place of the user.
"""

import json
import os
import re
import subprocess
import sys
import termios
import tty
from datetime import datetime
from pathlib import Path

from adapters import claude_code, claude_hooks, manifests
from adapters.claude_hooks import Choice, HooksError
from adapters.manifests import GROUPS, Manifest
from workflows.engine import config
from workflows.engine.config import CONNECTION

LABELS = {"read": "Reading", "write": "Creating and changing", "delete": "Deleting and merging"}
DECISIONS = {"allow": "Allow", "ask": "Ask me each time", "deny": "Block"}
WAYS = {
    False: "With nagare or its own connection",
    True: "Only with nagare. Block its connection and the terminal, in every project",
}


class Cancelled(Exception):
    """The user left without saving."""


def run() -> None:
    if not _in_terminal():
        raise HooksError("`nagare configure` needs a terminal, because only the user can answer.")
    path = claude_code.settings_file()
    known = manifests.load()
    mine = config.user_file()
    before = {file: _content(file) for file in (mine, path)}
    data, settings = config.load(), claude_hooks.load(path)
    print("Use the arrows and Enter. To leave without saving, press q.")
    print("Looking for the connections of Claude Code...", flush=True)
    found = connections()
    try:
        choices = interview(known, config.choices(data), found)
        updated = claude_hooks.render(settings, known, choices)
        chosen = config.with_choices(data, choices)
        if (chosen, updated) == (data, settings) and mine.exists():
            print("\nNothing changed.")
            return
        print(f"\nThis goes to {mine}, and to the hooks in {path}:")
        for manifest in known:
            print(describe(manifest, choices[manifest.name]))
        print("Your other hooks and settings stay as they are.")
        if not choose("Save?", {True: "Save", False: "Cancel"}, True):
            raise Cancelled
    except (Cancelled, KeyboardInterrupt, EOFError):
        print("\nCancelled. Nothing was saved.")
        return
    for file, content in before.items():
        if _content(file) != content:
            raise HooksError(f"{file} changed while you answered. Nothing was saved. Try again.")
    # If it stops between the two, they are different, and Nagare refuses every action.
    backups = [config.save(chosen) if chosen != data or not mine.exists() else None]
    backups.append(save(path, updated) if updated != settings else None)
    print(f"\nSaved in {mine} and {path}")
    for backup in filter(None, backups):
        print(f"What was there before is in {backup}")


def _content(path: Path) -> bytes | None:
    return path.read_bytes() if path.exists() else None


def _in_terminal() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def connections() -> dict[str, str]:
    """The connections of Claude Code, by the name they have in the hooks, with their address."""
    try:
        done = subprocess.run(
            ["claude", "mcp", "list"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {}
    found = re.findall(r"^(.+?): (https://\S+)", done.stdout, re.MULTILINE)
    return {re.sub(r"[^A-Za-z0-9_-]", "_", name): address for name, address in found}


def interview(
    known: list[Manifest], current: dict[str, Choice], found: dict[str, str]
) -> dict[str, Choice]:
    answers = {}
    for manifest in known:
        now = current[manifest.name]
        groups = dict(now.groups)
        enabled = choose(
            f"{manifest.title}: use it with Nagare and Claude?",
            {True: "Yes", False: "No, block everything"},
            now.enabled,
        )
        if enabled:
            for group in GROUPS:
                if manifest.actions[group]:
                    question = f"{manifest.title}: {LABELS[group].lower()}"
                    groups[group] = choose(question, DECISIONS, groups[group])
        names = {name for name, address in found.items() if _same_server(address, manifest.server)}
        names |= set(now.connections)
        connections = ask_names(manifest, sorted(names))
        closed = now.only_nagare
        if enabled:
            closed = choose(f"{manifest.title}: how can the chat use it?", WAYS, closed)
        answers[manifest.name] = Choice(enabled, groups, connections, closed)
    return answers


def _same_server(address: str, server: str) -> bool:
    return address == server or address.startswith(f"{server}/")


def ask_names(manifest: Manifest, names: list[str]) -> tuple[str, ...]:
    """A connection can have a name that only the user sees, such as in the desktop app."""
    print(f"\n{manifest.title}: connections of the chat: {', '.join(names) or 'none found'}")
    while True:
        text = input("  Others, separated by spaces, or Enter: ").split()
        wrong = [name for name in text if not CONNECTION.fullmatch(name)]
        if not wrong:
            return tuple(sorted({*names, *text}))
        print(f"  {wrong[0]} is not a name. Use the part between mcp__ and the next __")


def describe(manifest: Manifest, choice: Choice) -> str:
    lines = [f"  {manifest.title}"]
    if choice.enabled:
        lines += [
            f"    {LABELS[group]}: {DECISIONS[choice.groups[group]].lower()}"
            for group in GROUPS
            if manifest.actions[group]
        ]
        lines.append("    Anything that is not in the list: ask me each time")
    else:
        lines.append("    Everything: block")
    names = ", ".join(choice.connections) or "none"
    if choice.only_nagare:
        lines.append(f"    Connections of the chat that are blocked: {names}")
        lines.append(f"    Blocked in the terminal: {', '.join(terminal(manifest))}")
    else:
        lines.append(f"    The same rules for the connections of the chat: {names}")
    return "\n".join(lines)


def terminal(manifest: Manifest) -> list[str]:
    return [*manifest.programs, *(f"curl and wget to {name}" for name in manifest.addresses)]


def save(path: Path, settings: dict) -> Path | None:
    """Write the settings of Claude Code, and keep what was there."""
    backup, before = None, _content(path)
    if before is not None:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        backup = path.parent / claude_code.PROGRAM / "backups" / stamp / path.name
        claude_code.write(backup, before)
        # The settings may have private values, so the copy is as closed as the original.
        backup.chmod(path.stat().st_mode & 0o777)
    text = json.dumps(settings, indent=2, ensure_ascii=False) + "\n"
    claude_code.write(path.resolve(), text.encode())
    return backup


def choose[T](question: str, options: dict[T, str], now: T) -> T:
    """A menu. It starts at the choice of now, so Enter keeps it."""
    values = list(options)
    place = values.index(now)
    print(f"\n{question}")
    first = True
    while True:
        if not first:
            sys.stdout.write(f"\x1b[{len(values)}A")
        first = False
        for index, value in enumerate(values):
            mark, note = (">" if index == place else " "), (" (now)" if value == now else "")
            sys.stdout.write(f"\r\x1b[K  {mark} {options[value]}{note}\n")
        sys.stdout.flush()
        key = read_key()
        if key in (b"\x1b[A", b"\x1bOA"):
            place = (place - 1) % len(values)
        elif key in (b"\x1b[B", b"\x1bOB"):
            place = (place + 1) % len(values)
        elif key in (b"\r", b"\n"):
            return values[place]
        elif key in (b"\x03", b"\x04", b"q", b""):
            raise Cancelled


def read_key() -> bytes:
    terminal = sys.stdin.fileno()
    saved = termios.tcgetattr(terminal)
    try:
        tty.setraw(terminal, termios.TCSADRAIN)
        key = os.read(terminal, 1)
        return key + os.read(terminal, 2) if key == b"\x1b" else key
    finally:
        termios.tcsetattr(terminal, termios.TCSADRAIN, saved)
