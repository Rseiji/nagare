"""The access rules of the user, as hooks in the settings.json of Claude Code.

They are made from the settings of Nagare, which are in `workflows/engine/config.py`. Claude Code
applies them to the connections of the chat, and Nagare runs the same hooks before its own actions.
Each rule covers both: an action of Nagare has the name nagare__<service>__<action>, which no tool
of Claude Code has.
"""

import copy
import json
import re
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from adapters.manifests import GROUPS, Manifest

MARK = re.compile(r"Nagare \[([a-z0-9-]+):(read|write|delete|other|off|chat)\]")
PREFIX = re.compile(r"\^\(([A-Za-z0-9_|-]+)\)__")
# Simple text without quotes, because it goes inside a command.
REASONS = {
    "read": "reading",
    "write": "writing",
    "delete": "deleting",
    "other": "an action that is not in the list",
    "off": "the service is off",
    "chat": "the chat uses this service only with the nagare command",
}
STRICTEST = ("deny", "ask", "allow")
SECONDS = 10


class HooksError(Exception):
    """The settings cannot be read or do not have the expected format."""


@dataclass
class Choice:
    """What the user decided for a service."""

    enabled: bool
    groups: dict[str, str]
    connections: tuple[str, ...] = ()
    """How the chat names the connection to the service. It may have more than one."""
    only_nagare: bool = False
    """The chat cannot use its own connection, or the terminal, to reach the service."""


@dataclass(frozen=True)
class _Rule:
    service: str
    group: str
    decision: str
    connections: tuple[str, ...] = field(default=())


def load(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        raise HooksError(f"{path} cannot be read: {error}") from error
    hooks = data.get("hooks", {}) if isinstance(data, dict) else None
    if not isinstance(hooks, dict) or not isinstance(hooks.get("PreToolUse", []), list):
        raise HooksError(f"{path} does not have the format of Claude Code.")
    permissions = data.get("permissions", {})
    if not isinstance(permissions, dict) or not isinstance(permissions.get("deny", []), list):
        raise HooksError(f"{path} does not have the format of Claude Code.")
    return data


def read(settings: dict[str, Any]) -> dict[str, Choice]:
    """The choices that are in use, by service."""
    found: dict[str, Choice] = {}
    for entry in _entries(settings):
        for hook in entry["hooks"]:
            rule = _parse(entry, hook)
            if not rule:
                continue
            choice = found.setdefault(rule.service, Choice(True, {}))
            choice.connections = choice.connections or rule.connections
            if rule.group == "off":
                choice.enabled = False
            elif rule.group == "chat":
                choice.only_nagare = True
            elif rule.group in GROUPS:
                choice.groups[rule.group] = rule.decision
    return found


def follow(settings: dict[str, Any], manifest: Manifest, choice: Choice) -> bool:
    """Whether the hooks say the same as the choice. They do not if someone changed only one."""
    expected = read(render({}, [manifest], {manifest.name: choice}))
    denied = settings.get("permissions", {}).get("deny", [])
    closed = not choice.only_nagare or set(terminal_rules(manifest)) <= set(denied)
    return closed and read(settings).get(manifest.name) == expected[manifest.name]


def render(
    settings: dict[str, Any], manifests: list[Manifest], choices: dict[str, Choice]
) -> dict[str, Any]:
    """New settings with these choices. Everything that is not from Nagare stays as it was."""
    result = copy.deepcopy(settings)
    entries = result.setdefault("hooks", {}).setdefault("PreToolUse", [])
    kept = []
    for entry in entries:
        hooks = entry.get("hooks") if isinstance(entry, dict) else None
        if isinstance(hooks, list):
            left = [
                hook
                for hook in hooks
                if not ((rule := _parse(entry, hook)) and rule.service in choices)
            ]
            if hooks and not left:
                continue
            entry["hooks"] = left
        kept.append(entry)
    for manifest in manifests:
        if manifest.name in choices:
            kept += rules(manifest, choices[manifest.name])
    result["hooks"]["PreToolUse"] = kept
    _close_terminal(result, manifests, choices, read(settings))
    return result


def _close_terminal(
    settings: dict[str, Any],
    manifests: list[Manifest],
    choices: dict[str, Choice],
    before: dict[str, Choice],
) -> None:
    """Add or remove the rules for the terminal.

    They are permissions, not hooks: Claude Code separates the commands of a line before it
    compares them, and a hook would have to do that alone. Without the choice in `before`, an
    equal rule is from the user, and stays.
    """
    denied = settings.get("permissions", {}).get("deny", [])
    for manifest in manifests:
        if manifest.name not in choices:
            continue
        ours = terminal_rules(manifest)
        if manifest.name in before and before[manifest.name].only_nagare:
            denied = [rule for rule in denied if rule not in ours]
        if choices[manifest.name].only_nagare:
            denied = [*denied, *(rule for rule in ours if rule not in denied)]
    if denied or "deny" in settings.get("permissions", {}):
        settings.setdefault("permissions", {})["deny"] = denied


def terminal_rules(manifest: Manifest) -> list[str]:
    patterns = [f"{program} *" for program in manifest.programs]
    for address in manifest.addresses:
        patterns += [f"{client} *{address}*" for client in ("curl", "wget")]
    return [f"{tool}({pattern})" for tool in ("Bash", "PowerShell") for pattern in patterns]


def rules(manifest: Manifest, choice: Choice) -> list[dict[str, Any]]:
    names = [f"nagare__{manifest.name}"]
    chat = [f"mcp__{name}" for name in choice.connections]
    closed = []
    if choice.only_nagare:
        # The first name is of no tool. It keeps the choice when there is no connection.
        prefix = f"^({'|'.join([f'nagare-chat__{manifest.name}', *chat])})__"
        closed = [_entry(manifest.name, "chat", "deny", prefix)]
    else:
        names += chat
    prefix = f"^({'|'.join(names)})__"
    if not choice.enabled:
        return [_entry(manifest.name, "off", "deny", prefix), *closed]
    result = []
    for group in GROUPS:
        if manifest.actions[group]:
            matcher = f"{prefix}({'|'.join(manifest.actions[group])})$"
            result.append(_entry(manifest.name, group, choice.groups[group], matcher))
    known = "|".join(action for group in GROUPS for action in manifest.actions[group])
    return [*result, _entry(manifest.name, "other", "ask", f"{prefix}(?!({known})$)"), *closed]


def decide(settings: dict[str, Any], service: str, action: str) -> tuple[str, str] | None:
    """Run the hooks of Nagare for an action, as Claude Code would.

    The strictest answer wins. A hook that fails denies. None means that there is no rule.
    """
    if settings.get("disableAllHooks"):
        return "deny", "the hooks are turned off in the settings"
    tool = f"nagare__{service}__{action}"
    found = []
    for entry in _entries(settings):
        for hook in entry["hooks"]:
            rule = _parse(entry, hook)
            if rule and rule.service == service and re.search(entry["matcher"], tool):
                found.append(_run(hook["command"], tool))
    return min(found, key=lambda answer: STRICTEST.index(answer[0])) if found else None


def _entry(service: str, group: str, decision: str, matcher: str) -> dict[str, Any]:
    answer = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": f"Nagare [{service}:{group}] {REASONS[group]}",
        }
    }
    # This line works the same in sh, bash and PowerShell.
    command = f"echo '{json.dumps(answer, separators=(',', ':'))}'"
    return {
        "matcher": matcher,
        "hooks": [{"type": "command", "command": command, "onFailure": "block"}],
    }


def _entries(settings: dict[str, Any]) -> Iterator[dict[str, Any]]:
    for entry in settings.get("hooks", {}).get("PreToolUse", []):
        if (
            isinstance(entry, dict)
            and isinstance(entry.get("matcher"), str)
            and isinstance(entry.get("hooks"), list)
        ):
            yield entry


def _parse(entry: dict[str, Any], hook: Any) -> _Rule | None:
    """A hook is from Nagare when it has the mark and the matcher that Nagare writes."""
    command = hook.get("command") if isinstance(hook, dict) else None
    matcher = entry.get("matcher")
    if not isinstance(command, str) or not isinstance(matcher, str):
        return None
    mark = MARK.search(command)
    prefix = PREFIX.match(matcher)
    decision = re.search(r'"permissionDecision":"(allow|ask|deny)"', command)
    if not mark or not prefix:
        return None
    names = prefix[1].split("|")
    if f"{'nagare-chat' if mark[2] == 'chat' else 'nagare'}__{mark[1]}" not in names:
        return None
    connections = tuple(name.removeprefix("mcp__") for name in names if name.startswith("mcp__"))
    # Without a clear answer it is still ours, and it counts as the strictest one.
    return _Rule(mark[1], mark[2], decision[1] if decision else "deny", connections)


def _run(command: str, tool: str) -> tuple[str, str]:
    question = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": {}}
    try:
        done = subprocess.run(
            ["sh", "-c", command],
            input=json.dumps(question),
            capture_output=True,
            text=True,
            timeout=SECONDS,
            check=True,
        )
        answer = json.loads(done.stdout)["hookSpecificOutput"]
        decision, reason = answer["permissionDecision"], answer["permissionDecisionReason"]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return "deny", "its hook failed"
    if decision not in STRICTEST:
        return "deny", "its hook gave an unknown answer"
    return decision, str(reason)
