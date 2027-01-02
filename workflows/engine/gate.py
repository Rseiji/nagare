"""The check before every action in an outside service.

The rules are in the settings of Nagare, and the hooks of Claude Code are made from them. Both are
read again before each action. If they are not the same, or there is no rule, nothing is done.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any, Protocol

from adapters import claude_code, claude_hooks, manifests
from workflows.engine import config

ANY = "*"
CONFIGURE = "Run `nagare configure` in a terminal to choose what is allowed."

_approved: ContextVar[frozenset[str]] = ContextVar("approved", default=frozenset())


class AccessError(Exception):
    """The rules of the user do not let this action happen."""


class NeedsApproval(AccessError):
    """The user wants to decide each time."""

    def __init__(self, service: str, action: str):
        super().__init__(f"{service}: {action} needs the approval of the user.")
        self.name = f"{service}:{action}"


class Actions(Protocol):
    def call(self, action: str, arguments: dict[str, Any]) -> dict[str, Any]: ...


class Gate:
    """Stands in front of a service. Nothing else may hold the connection."""

    def __init__(self, service: str, actions: Actions, settings: Path | None = None):
        self._service = service
        self._actions = actions
        self._settings = settings

    def call(self, action: str, arguments: dict[str, Any]) -> dict[str, Any]:
        check(self._service, action, self._settings)
        return self._actions.call(action, arguments)


@contextmanager
def approve(names: list[str]) -> Iterator[None]:
    """What the user approved, such as linear:UpdateIssue. It never goes over a block."""
    token = _approved.set(frozenset(names))
    try:
        yield
    finally:
        _approved.reset(token)


def check(service: str, action: str, settings: Path | None = None) -> None:
    """Return only if the action may happen now."""
    path = settings or claude_code.settings_file()
    hooks = claude_hooks.load(path)
    if not follows(hooks, service):
        raise AccessError(
            f"{service}: {action} was refused. The access rules in {config.user_file()} "
            f"are not the ones in {path}. "
            f"{CONFIGURE}"
        )
    answer = claude_hooks.decide(hooks, service, action)
    if answer is None:
        raise AccessError(f"{service}: there is no rule for {action} in {path}. {CONFIGURE}")
    decision, reason = answer
    if decision == "deny":
        raise AccessError(f"{service}: {action} is blocked in {path} ({reason}). {CONFIGURE}")
    if decision != "allow" and not _approved.get() & {ANY, f"{service}:{action}"}:
        raise NeedsApproval(service, action)


def follows(hooks: dict[str, Any], service: str) -> bool:
    """Whether the user chose the rules of this service, and nobody changed one of the files."""
    choice = config.choices(config.load()).get(service)
    found = [manifest for manifest in manifests.load() if manifest.name == service]
    exists = config.user_file().exists()
    return bool(exists and choice and found and claude_hooks.follow(hooks, found[0], choice))


def refuse_blocked(needs: tuple[tuple[str, str], ...], settings: Path | None = None) -> None:
    """Stop before any work if something that will be needed is blocked."""
    with approve([ANY]):
        for service, action in needs:
            check(service, action, settings)
