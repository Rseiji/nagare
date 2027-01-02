"""Linear with fake actions. They follow the real answers, but do not check the real service."""

import pytest

from workflows.engine.board import Stage
from workflows.engine.linear import Linear, LinearError

STATES = [{"id": "s1", "name": "Todo"}, {"id": "s2", "name": "In Review"}]


def card(**values):
    return {
        "id": "parent-id",
        "identifier": "RSE-1",
        "title": "Feature",
        "description": "",
        "url": "url",
        "trashed": False,
        "status": "Todo",
        "team": {"id": "team-id"},
        "project": None,
        **values,
    }


class Actions:
    def __init__(self):
        self.cards = [card()]
        self.comments = []
        self.created = []

    def call(self, action, arguments):
        return getattr(self, action)(**arguments)

    def RetrieveEntities(self, entities, selectByType):
        [wanted] = entities
        if wanted["type"] == "Team":
            return {"entities": [{"id": wanted["id"], "issueStates": STATES}]}
        found = [item for item in self.cards if wanted["id"] in (item["id"], item["identifier"])]
        window = selectByType["Issue"].get("comments")
        if window:
            end = window["offset"] + window["limit"]
            comments = {
                "items": [{"body": text} for text in self.comments[window["offset"] : end]],
                "page": {"hasMore": end < len(self.comments)},
            }
            found = [{**item, "comments": comments} for item in found]
        return {"entities": found}

    def ListIssues(self, view, archiveMode, filter, select):
        trashed = archiveMode == "trashed"
        text = filter["description"]["$contains"]
        return {
            "issues": [
                item
                for item in self.cards
                if text in item["description"] and item["trashed"] == trashed
            ]
        }

    def CreateIssue(self, **values):
        self.created.append(values)
        number = len(self.cards) + 1
        new = card(
            id=f"id-{number}",
            identifier=f"RSE-{number}",
            title=values["title"],
            description=values["description"],
        )
        self.cards.append(new)
        return {"issue": {"id": new["id"], "identifier": new["identifier"]}}

    def SearchEntities(self, queries, entityType):
        if entityType == "Project":
            team = {"id": "team-id", "key": "RSE"}
            names = ["Nagare", "Nagare Benchmarks"]
            return {"results": [{"id": name, "name": name, "leadTeam": team} for name in names]}
        return {"results": self.cards}

    def UpdateIssue(self, issue, **changes):
        [found] = [item for item in self.cards if item["id"] == issue["id"]]
        if "state" in changes:
            [name] = [item["name"] for item in STATES if item["id"] == changes["state"]["id"]]
            found["status"] = name
        for name in ("title", "description"):
            if name in changes:
                found[name] = changes[name]
        return {"issue": {"id": found["id"]}}

    def PostComment(self, target, body):
        assert target == {"type": "Issue", "id": "parent-id"}
        self.comments.append(body)
        return {}


@pytest.fixture
def actions():
    return Actions()


@pytest.fixture
def linear(actions):
    return Linear(actions, {Stage.WAITING: "In Review"})


def test_a_card_can_be_read_described_and_moved(linear):
    found = linear.card("RSE-1")
    assert (found.state, found.description, found.details["project"]) == ("Todo", "", None)
    assert linear.describe(found, "the spec").description == "the spec"
    assert linear.move(found, "In Review").state == "In Review"
    assert linear.move(found, Stage.WAITING).state == "In Review"


def test_an_edit_keeps_what_was_not_given(linear):
    found = linear.edit(linear.card("RSE-1"), "New", None)
    assert (found.title, found.description, found.state) == ("New", "", "Todo")
    found = linear.edit(found, None, "Text")
    assert (found.title, found.description) == ("New", "Text")


def test_a_missing_card_is_reported(linear):
    with pytest.raises(LinearError, match="did not find RSE-9"):
        linear.card("RSE-9")


def test_an_unknown_state_is_reported(linear):
    with pytest.raises(LinearError, match="It has: Todo, In Review"):
        linear.move(linear.card("RSE-1"), "Doing")


def subtask(linear, run_id="rse-1-1", name="part-1"):
    return linear.create_subtask(linear.card("RSE-1"), run_id, name, "Part", "Text")


def test_a_subtask_is_created_once(actions, linear):
    first = subtask(linear)
    assert subtask(linear) == first
    assert len(actions.created) == 1
    assert first.description.startswith("Text\n")
    assert subtask(linear, name="part-2").id != first.id
    assert subtask(linear, run_id="rse-1-2").id != first.id


def test_a_subtask_stays_in_the_project_of_its_parent(actions, linear):
    subtask(linear)
    assert "project" not in actions.created[0]
    actions.cards[0]["project"] = {"id": "project-id"}
    subtask(linear, name="part-2")
    assert actions.created[1]["project"] == {"id": "project-id"}
    assert actions.created[1]["parent"] == {"id": "parent-id"}


def test_a_subtask_the_user_deleted_does_not_come_back(actions, linear):
    subtask(linear)
    actions.cards[1]["trashed"] = True
    with pytest.raises(LinearError, match="was deleted"):
        subtask(linear)
    assert len(actions.created) == 1


def test_a_comment_is_written_once(actions, linear):
    found = linear.card("RSE-1")
    for _ in range(2):
        linear.comment(found, "rse-1-1", "ignored-1", "Ignored by the user.")
    linear.comment(found, "rse-1-1", "ignored-2", "Ignored by the user.")
    assert len(actions.comments) == 2


def test_an_old_comment_is_found_in_a_long_list(actions, linear):
    found = linear.card("RSE-1")
    linear.comment(found, "rse-1-1", "ignored-1", "Ignored by the user.")
    actions.comments[:0] = ["another"] * 120
    linear.comment(found, "rse-1-1", "ignored-1", "Ignored by the user.")
    assert len(actions.comments) == 121


def test_a_card_is_created_once_in_its_project(actions, linear):
    first = linear.create("Nagare", "Title", "Text")
    assert linear.create("Nagare", "Title", "Text") == first
    [created] = actions.created
    assert (created["project"], created["team"]) == ({"id": "Nagare"}, {"id": "team-id"})
    assert [item.code for item in linear.search("title")] == ["RSE-1", "RSE-2"]
    with pytest.raises(LinearError, match="Nagare Benchmarks"):
        linear.create("Naga", "Title", "Text")
