"""Runs a flow in its own process and kills it, with SIGKILL, inside the chosen step.

Usage: python crash_flow.py <run id> <step to die in, or "none">
"""

import os
import signal
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from workflows.engine.agent import AgentReply, FakeAgent
from workflows.engine.flow import Context, Done, Step, Workflow, advance
from workflows.engine.state import open_run

NAMES = ["one", "two", "three"]


def build(die_in: str | None = None) -> Workflow:
    def action(name: str):
        def act(context: Context) -> Done:
            context.ask_agent(name, "build")
            if name == die_in:
                os.kill(os.getpid(), signal.SIGKILL)
            return Done({"from": name})

        return act

    steps = [Step(name, name, name, action(name)) for name in NAMES]
    return Workflow("crash", lambda results: steps)


if __name__ == "__main__":
    agent = FakeAgent(lambda request: AgentReply("done", "ok"))
    with open_run(sys.argv[1]) as run:
        while run.data["status"] == "ready":
            advance(run, build(sys.argv[2]), agent)
