"""What the engine asks of an agent and what it gets back."""

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Protocol

Level = Literal["simple", "medium", "complex"]

MODELS: dict[Level, str] = {"simple": "haiku", "medium": "sonnet", "complex": "opus"}
TIMEOUT_SECONDS = 30 * 60


def model_for(level: Level, correction: int) -> str:
    """Pick the model. The second correction goes up one level."""
    levels = list(MODELS)
    index = levels.index(level) + (1 if correction >= 2 else 0)
    return MODELS[levels[min(index, len(levels) - 1)]]


@dataclass(frozen=True)
class Usage:
    """What one call used. The cost is an estimate, not a bill."""

    input_tokens: int = 0
    cached_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


@dataclass(frozen=True)
class AgentRequest:
    step: str
    prompt: str
    model: str
    workspace: Path | None = None
    """The copy of the project. The agent sees nothing else."""
    can_edit: bool = False
    check_command: str | None = None
    """The only terminal command the agent may run."""
    data_schema: dict[str, Any] | None = None
    """JSON Schema of the extra data the step needs."""
    correction: int = 0
    feedback: str | None = None
    budget_usd: float | None = None
    timeout_seconds: float = TIMEOUT_SECONDS


@dataclass(frozen=True)
class AgentReply:
    status: Literal["done", "stuck", "off_script"]
    summary: str
    """The agent's own words. Never use them to decide whether the work is right."""
    data: dict[str, Any] = field(default_factory=dict)
    usage: Usage = field(default_factory=Usage)
    denied: list[str] = field(default_factory=list)
    """What the agent tried and was not allowed to do."""


class AgentError(Exception):
    """The call did not produce a usable reply."""

    def __init__(self, message: str, usage: Usage | None = None):
        super().__init__(message)
        self.usage = usage or Usage()


class AgentPaused(AgentError):
    """The subscription has no usage left for now."""


class BudgetReached(AgentError):
    """The run spent what it was allowed to."""


class Agent(Protocol):
    def run(self, request: AgentRequest) -> AgentReply: ...


class FakeAgent:
    """Answers with a function. It spends no tokens and proves nothing about skills."""

    def __init__(self, reply: Callable[[AgentRequest], AgentReply]):
        self._reply = reply

    def run(self, request: AgentRequest) -> AgentReply:
        return self._reply(request)
