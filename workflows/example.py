"""A small flow with a fake agent, to try the engine without spending tokens."""

from workflows.engine.agent import AgentReply, AgentRequest, FakeAgent
from workflows.engine.flow import Ask, Context, Done, Failed, Outcome, Step, Stop, Workflow


def approve_spec(context: Context) -> Outcome:
    if context.answer is None:
        return Ask(
            f"Do you approve this spec?\n\n{context.spec.strip()}",
            {"approve": "Start the work", "reject": "End the run"},
        )
    if context.answer.choice == "reject":
        return Stop(context.answer.note or "The spec was rejected.")
    return Done()


def implement(context: Context) -> Outcome:
    reply = context.ask_agent(context.spec, "build")
    return Done(reply.data)


def verify(context: Context) -> Outcome:
    if not context.result("implement")["works"]:
        return Failed("The fake test failed, as expected on the first try.")
    return Done()


def finish(context: Context) -> Outcome:
    return Done()


def _reply(request: AgentRequest) -> AgentReply:
    """Get it wrong on the first try, so the correction is visible."""
    return AgentReply("done", "Fake work.", {"works": request.correction > 0})


AGENT = FakeAgent(_reply)

STEPS = [
    Step("approve-spec", "Approve the spec", "you decide whether the work starts", approve_spec),
    Step("implement", "Implement", "a fake agent pretends to write the code", implement),
    Step(
        "verify",
        "Verify",
        "the script checks the work",
        verify,
        corrected_by="implement",
    ),
    Step("finish", "Finish", "the script closes the run", finish),
]

WORKFLOW = Workflow("example", lambda results: STEPS)
