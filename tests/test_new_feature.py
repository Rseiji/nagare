import pytest

from workflows import new_feature, spec
from workflows.engine.agent import AgentReply, FakeAgent
from workflows.engine.flow import FlowError, advance, answer, first_step
from workflows.engine.linear import Card
from workflows.engine.state import create_run, load_run

SPEC = """# Contador de palavras

## Problema
Contar palavras à mão demora.

## O que entra
Um comando que conta as palavras de um arquivo.

## O que fica de fora
Arquivos PDF.

## Critérios de aceite
1. Para um arquivo com "a b", mostra 2.
2. Se o arquivo não existe, mostra "não encontrado".

## Tecnologia e limites
Python, sem bibliotecas.
"""


def option(name):
    return {
        "name": name,
        "summary": "A short summary.",
        "modules": [{"name": "app.py", "responsibility": "counts"}],
        "data": "None is kept.",
        "libraries": [],
        "strengths": "Small.",
        "weaknesses": "Reads the whole file.",
    }


PROPOSAL = {
    "options": [option("One file"), option("Two files")],
    "recommended": 1,
    "reason": "Less code.",
}


class FakeLinear:
    def __init__(self, description="Quero contar palavras."):
        self.saved = Card("id", "RSE-1", "Contador", description, "Todo", "url", "team", None)
        self.states = []

    def card(self, code):
        assert code == "rse-1"
        return self.saved

    def _change(self, **values):
        self.saved = Card(**{**self.saved.__dict__, **values})
        return self.saved

    def describe(self, card, description):
        return self._change(description=description)

    def move(self, card, state):
        self.states.append(state)
        return self._change(state=state)


class Session:
    """One run of the workflow, read from the disk before each command."""

    def __init__(self, linear, *replies):
        self.linear = linear
        self.workflow = new_feature.build(lambda: linear)
        self.requests = []
        self.replies = list(replies) or [AgentReply("done", "ok", PROPOSAL)]
        self.id = create_run(
            self.workflow.name, "RSE-1", SPEC, first_step(self.workflow), "contador"
        ).id

    def _reply(self, request):
        self.requests.append(request)
        return self.replies.pop(0)

    def run(self):
        run = load_run(self.id)
        while run.data["status"] == "ready":
            advance(run, self.workflow, FakeAgent(self._reply))
        return run.data

    def answer(self, choice, note=None):
        answer(load_run(self.id), self.workflow, choice, note)
        return self.run()


def test_nothing_changes_before_the_spec_is_approved():
    linear = FakeLinear()
    session = Session(linear)
    data = session.run()
    assert (data["status"], data["step"]) == ("waiting", "approve-spec")
    assert "Contar palavras à mão" in data["question"]["text"]
    assert "private repository called contador" in data["question"]["text"]
    assert linear.saved.description == "Quero contar palavras."
    assert (linear.states, session.requests) == ([], [])

    assert session.answer("reject", "ainda não")["status"] == "stopped"
    assert linear.saved.description == "Quero contar palavras."
    assert session.requests == []


def test_the_approved_spec_and_the_chosen_design_go_to_the_card():
    linear = FakeLinear()
    session = Session(linear)
    session.run()
    data = session.answer("approve")
    assert (data["status"], data["step"]) == ("waiting", "choose-design")
    assert "recommends option 1: Less code." in data["question"]["text"]
    assert linear.saved.description.startswith(SPEC.strip())
    assert "Chosen design" not in linear.saved.description
    assert linear.states == ["In Progress", "In Review"]

    data = session.answer("2")
    assert data["status"] == "done"
    assert "## Chosen design: Two files" in linear.saved.description
    assert linear.saved.description.endswith("## Original request\n\nQuero contar palavras.")
    assert linear.saved.state == "In Progress"


def test_the_agent_gets_the_skill_and_the_spec_and_cannot_edit():
    session = Session(FakeLinear())
    session.run()
    session.answer("approve")
    (request,) = session.requests
    assert request.prompt.startswith("# Design")
    assert SPEC in request.prompt
    assert request.model == "opus"
    assert (request.can_edit, request.check_command) == (False, None)
    assert list(request.workspace.iterdir()) == []


def test_the_user_can_ask_for_other_designs_as_often_as_needed():
    other = {**PROPOSAL, "recommended": 2}
    replies = [AgentReply("done", "ok", data) for data in (PROPOSAL, other, PROPOSAL, other)]
    session = Session(FakeLinear(), *replies)
    session.run()
    session.answer("approve")
    for _ in range(3):
        data = session.answer("redo", "sem classes")
        assert data["step"] == "choose-design"
    assert [request.correction for request in session.requests] == [0, 0, 0, 0]
    assert session.requests[1].feedback == "sem classes"
    assert session.answer("1")["status"] == "done"


def test_a_stuck_agent_calls_the_user_and_gets_the_note():
    session = Session(
        FakeLinear(),
        AgentReply("stuck", "Criterion 2 contradicts criterion 1."),
        AgentReply("done", "ok", PROPOSAL),
    )
    session.run()
    data = session.answer("approve")
    assert "contradicts" in data["question"]["text"]
    data = session.answer("retry", "vale o critério 1")
    assert data["step"] == "choose-design"
    assert "vale o critério 1" in session.requests[1].prompt


def test_a_second_run_does_not_pile_up_text_in_the_card():
    linear = FakeLinear()
    first = Session(linear)
    first.run()
    first.answer("approve")
    first.answer("1")
    once = linear.saved.description
    second = Session(linear)
    second.run()
    second.answer("approve")
    second.answer("1")
    assert linear.saved.description == once


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (("# Contador de palavras", "Contador"), "title"),
        (("## O que fica de fora\nArquivos PDF.\n", ""), "it has 4"),
        (("Arquivos PDF.", ""), "'O que fica de fora' is empty"),
        (('1. Para um arquivo com "a b", mostra 2.', "- mostra 2"), "numbered"),
        (("2. Se", "3. Se"), "numbered"),
    ],
)
def test_a_spec_out_of_format_is_refused(change, message):
    assert change[0] in SPEC
    with pytest.raises(FlowError, match=message):
        new_feature.check(SPEC.replace(*change), "contador")


@pytest.mark.parametrize("repository", [None, "", "a/b", "-x"])
def test_the_repository_name_is_required(repository):
    with pytest.raises(FlowError, match="--repository"):
        new_feature.check(SPEC, repository)


def test_the_spec_gives_its_criteria():
    parsed = spec.parse(SPEC)
    assert parsed.title == "Contador de palavras"
    assert parsed.criteria[0] == 'Para um arquivo com "a b", mostra 2.'
    assert len(parsed.criteria) == 2


def test_the_example_in_the_spec_skill_follows_the_format():
    example = new_feature.skill("nagare-spec").split("```markdown\n")[1].split("```")[0]
    assert len(spec.parse(example).criteria) == 2


def test_the_header_of_a_skill_does_not_reach_the_agent():
    assert "description:" not in new_feature.skill("nagare-design")
