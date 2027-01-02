"""What the engine expects from an agent. The real one comes in the next stage."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol


@dataclass(frozen=True)
class Usage:
    """What one call used. The cost is an estimate, not a bill."""

    model: str = "fake"
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


@dataclass(frozen=True)
class AgentRequest:
    step: str
    prompt: str
    correction: int = 0
    feedback: str | None = None


@dataclass(frozen=True)
class AgentReply:
    status: Literal["done", "stuck", "off_script"]
    summary: str
    data: dict[str, Any] = field(default_factory=dict)
    usage: Usage = field(default_factory=Usage)


class Agent(Protocol):
    def run(self, request: AgentRequest) -> AgentReply: ...


class FakeAgent:
    """Answers with a function. It spends no tokens and proves nothing about skills."""

    def __init__(self, reply: Callable[[AgentRequest], AgentReply]):
        self._reply = reply

    def run(self, request: AgentRequest) -> AgentReply:
        return self._reply(request)
