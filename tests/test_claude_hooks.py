"""The access rules in the settings of Claude Code, without opening it."""

import copy
import json
import re
from pathlib import Path

import pytest

from adapters import claude_hooks, manifests
from adapters.claude_hooks import Choice, HooksError, decide, read, render
from adapters.manifests import ManifestError

ROOT = Path(__file__).parent.parent
LINEAR = next(item for item in manifests.load() if item.name == "linear")
ALLOW = {"read": "allow", "write": "allow", "delete": "deny"}


def settings(choice=None, before=None):
    choice = choice or Choice(True, ALLOW, ("claude_ai_Linear",))
    return render(before or {}, [LINEAR], {"linear": choice})


def matching(found, tool):
    return [
        json.loads(hook["command"][6:-1])["hookSpecificOutput"]["permissionDecision"]
        for entry in found["hooks"]["PreToolUse"]
        for hook in entry["hooks"]
        if re.search(entry["matcher"], tool)
    ]


@pytest.mark.parametrize(
    ("action", "decision"),
    [
        ("ListIssues", "allow"),
        ("UpdateIssue", "allow"),
        ("DeleteIssue", "deny"),
        ("MergePullRequest", "deny"),
        ("SomethingNew", "ask"),
        ("UpdateIssueAndMore", "ask"),
    ],
)
def test_the_chat_and_nagare_get_the_same_answer(action, decision):
    found = settings()
    assert matching(found, f"mcp__claude_ai_Linear__{action}") == [decision]
    assert decide(found, "linear", action)[0] == decision


def test_other_tools_are_not_touched():
    found = settings()
    for tool in ("Bash", "mcp__other__UpdateIssue", "mcp__claude_ai_Linear_2__UpdateIssue"):
        assert matching(found, tool) == []


def test_a_service_that_is_off_blocks_everything():
    found = settings(Choice(False, ALLOW, ("a", "b")))
    for tool in ("mcp__a__ListIssues", "mcp__b__Anything"):
        assert matching(found, tool) == ["deny"]
    assert decide(found, "linear", "ListIssues")[0] == "deny"
    assert read(found)["linear"].enabled is False


CLOSED = Choice(True, ALLOW, ("one", "two"), only_nagare=True)


def test_the_chat_can_be_left_only_with_nagare():
    found = settings(CLOSED)
    for name in ("one", "two"):
        assert matching(found, f"mcp__{name}__ListIssues") == ["deny"]
    assert decide(found, "linear", "ListIssues")[0] == "allow"
    assert decide(found, "linear", "DeleteIssue")[0] == "deny"
    assert read(found) == {"linear": CLOSED}
    assert "Bash(curl *linear.app*)" in found["permissions"]["deny"]
    assert settings(CLOSED, found) == found
    without = Choice(True, ALLOW, (), only_nagare=True)
    assert read(settings(without)) == {"linear": without}


def test_opening_the_chat_again_keeps_the_rules_of_the_user():
    mine = {"permissions": {"deny": ["Bash(rm *)", "Bash(wget *linear.app*)"], "ask": ["Edit"]}}
    assert settings(before=mine)["permissions"] == mine["permissions"]
    closed = settings(CLOSED, {"permissions": {"deny": ["Bash(rm *)"]}})
    assert settings(before=closed)["permissions"] == {"deny": ["Bash(rm *)"]}


def test_the_terminal_of_each_service_is_closed():
    github = next(item for item in manifests.load() if item.name == "github")
    assert claude_hooks.terminal_rules(github) == [
        f"{tool}({pattern})"
        for tool in ("Bash", "PowerShell")
        for pattern in ("gh *", "curl *api.github.com*", "wget *api.github.com*")
    ]


def test_the_choices_can_be_read_again():
    choice = Choice(True, {"read": "allow", "write": "ask", "delete": "deny"}, ("one", "two"))
    assert read(settings(choice)) == {"linear": choice}
    assert read({}) == {}


def test_what_the_user_has_stays():
    mine = {
        "theme": "dark",
        "hooks": {
            "Stop": [{"hooks": []}],
            "PreToolUse": [
                {"matcher": "*", "hooks": [{"type": "command", "command": "mine"}]},
                {"matcher": "Bash", "hooks": []},
            ],
        },
    }
    before = copy.deepcopy(mine)
    once = settings(before=mine)
    assert mine == before
    assert once["hooks"]["PreToolUse"][:2] == before["hooks"]["PreToolUse"]
    assert once["theme"] == "dark"
    assert settings(before=once) == once
    off = settings(Choice(False, ALLOW), once)
    assert len(off["hooks"]["PreToolUse"]) == 3


def test_without_a_rule_there_is_no_answer():
    assert decide({}, "linear", "ListIssues") is None
    assert decide(settings(), "github", "ListIssues") is None


def broken(command):
    found = settings()
    found["hooks"]["PreToolUse"][0]["hooks"][0]["command"] = command
    return found


@pytest.mark.parametrize(
    "command",
    [
        "exit 1 # Nagare [linear:read]",
        "echo nothing # Nagare [linear:read]",
        "echo '{}' # Nagare [linear:read]",
        'echo \'{"hookSpecificOutput":{"permissionDecision":"yes",'
        '"permissionDecisionReason":"Nagare [linear:read]"}}\'',
    ],
)
def test_a_hook_that_fails_denies(command):
    assert decide(broken(command), "linear", "ListIssues")[0] == "deny"


def test_the_strictest_answer_wins():
    found = settings()
    twice = copy.deepcopy(found["hooks"]["PreToolUse"][0])
    twice["hooks"][0]["command"] = twice["hooks"][0]["command"].replace('"allow"', '"deny"')
    found["hooks"]["PreToolUse"].append(twice)
    assert decide(found, "linear", "ListIssues")[0] == "deny"


def test_hooks_that_are_turned_off_deny():
    assert decide({**settings(), "disableAllHooks": True}, "linear", "ListIssues")[0] == "deny"


@pytest.mark.parametrize(
    "text", ["{", "[]", '{"permissions": []}', '{"hooks": []}', '{"hooks": {"PreToolUse": {}}}']
)
def test_settings_that_cannot_be_read_are_refused(tmp_path, text):
    (tmp_path / "settings.json").write_text(text)
    with pytest.raises(HooksError, match=r"settings\.json"):
        claude_hooks.load(tmp_path / "settings.json")


def test_the_example_is_what_nagare_writes():
    example = json.loads((ROOT / "config" / "claude-code.settings.example.json").read_text())
    assert example == settings(Choice(True, LINEAR.defaults, ("linear",)))


# The files of the services.


def manifest(tmp_path, **changes):
    data = json.loads((manifests.FOLDER / "linear.json").read_text())
    (tmp_path / "service.json").write_text(json.dumps({**data, **changes}))
    return manifests.load(tmp_path)


def test_the_template_has_the_fields_of_a_service():
    template = json.loads((manifests.FOLDER.parent / "template.json").read_text())
    real = json.loads((manifests.FOLDER / "linear.json").read_text())
    assert template.keys() == real.keys()
    assert template["detect"].keys() == real["detect"].keys()
    assert template["defaults"].keys() == real["defaults"].keys()


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"schemaVersion": 2}, "schemaVersion"),
        ({"name": "Linear!"}, "name"),
        ({"actions": {"read": ["A"], "write": ["A"], "delete": []}}, "more than one"),
        ({"actions": {"read": ["A|B"], "write": [], "delete": []}}, "not the name"),
        ({"actions": {"read": [], "write": [], "delete": []}}, "no actions"),
        ({"actions": {"read": []}}, "missing"),
        ({"terminal": {"programs": ["a b"], "addresses": []}}, "programs"),
        ({"terminal": {"programs": [], "addresses": ["https://a.com"]}}, "addresses"),
        ({"defaults": {"enabled": True, "read": "yes", "write": "ask", "delete": "deny"}}, "read"),
    ],
)
def test_a_wrong_file_is_refused(tmp_path, changes, message):
    with pytest.raises(ManifestError, match=message):
        manifest(tmp_path, **changes)
