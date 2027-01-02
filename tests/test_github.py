"""GitHub with a small program in the place of `gh`. Nothing leaves the machine."""

import json
import sys

import pytest

from adapters import manifests
from workflows.engine.gate import AccessError
from workflows.engine.github import CREATES, MERGES, NEEDS, GitHub, GitHubError

# Keeps its data in a file, as GitHub would between two runs of the script.
FAKE = """
import json, sys
from urllib.parse import parse_qs, urlsplit
store = {store!r}
data = json.load(open(store))
_, _, _, method, path, *rest = sys.argv
body = json.load(sys.stdin) if rest else None
data["calls"].append([method, path])
url = urlsplit(path)
parts = url.path.split("/")
if data.get("down"):
    sys.exit("gh: Server Error (HTTP 502)")
if path == "user":
    answer = {{"login": "me"}}
elif path == "user/repos":
    name = "me/" + body["name"]
    answer = {{**body, "full_name": name, "clone_url": "https://github.com/" + name + ".git",
              "default_branch": "main"}}
    data["repos"][name] = answer
elif path.endswith("/git/refs"):
    answer = {{"ref": body["ref"], "object": {{"sha": body["sha"]}}}}
    data["refs"][body["ref"]] = answer
elif "/git/ref/heads/" in path:
    answer = data["refs"].get("refs/heads/" + path.split("/git/ref/heads/")[1])
elif parts[-1] == "pulls" and method == "POST":
    number = len(data["pulls"]) + 1
    answer = {{"number": number, "html_url": "url/" + str(number), "state": "open",
              "merged_at": None, **body}}
    data["pulls"].append(answer)
elif parts[-1] == "pulls":
    head = parse_qs(url.query)["head"][0].split(":")[1]
    answer = [pull for pull in data["pulls"] if pull["head"] == head]
elif parts[-1] == "merge":
    if body["sha"] != "abc":
        sys.exit("gh: Head branch was modified (HTTP 409)")
    data["pulls"][int(parts[-2]) - 1]["merged_at"] = "now"
    answer = {{"merged": True}}
elif "pulls" in parts:
    pull = data["pulls"][int(parts[-1]) - 1]
    base = {{"ref": pull["base"], "repo": {{"default_branch": data.get("default", "main")}}}}
    answer = {{**pull, "head": {{"sha": "abc"}}, "base": base}}
elif parts[-1] == "check-runs":
    assert parts[-2] == "abc"
    answer = {{"check_runs": [{{"name": "lint", "status": "completed", "conclusion": "failure"}},
                             {{"name": "tests", "status": "in_progress", "conclusion": None}}]}}
else:
    answer = data["repos"].get("/".join(parts[1:]))
json.dump(data, open(store, "w"))
if answer is None:
    sys.exit("gh: Not Found (HTTP 404)")
print(json.dumps(answer))
"""


class Server:
    def __init__(self, folder):
        self._store = folder / "store.json"
        self._store.write_text(json.dumps({"repos": {}, "pulls": [], "refs": {}, "calls": []}))
        program = folder / "gh"
        program.write_text(f"#!{sys.executable}\n" + FAKE.format(store=str(self._store)))
        program.chmod(0o755)
        self.checked = []
        self.blocked = None
        self.github = GitHub(str(program), self._check)

    def _check(self, service, action):
        assert ("github", action) in (*NEEDS, *CREATES, *MERGES) and service == "github"
        self.checked.append(action)
        if action == self.blocked:
            raise AccessError(action)

    @property
    def data(self):
        return json.loads(self._store.read_text())

    def change(self, **values):
        self._store.write_text(json.dumps({**self.data, **values}))

    def count(self, method):
        return sum(call[0] == method for call in self.data["calls"])


@pytest.fixture
def server(tmp_path):
    return Server(tmp_path)


def test_a_repository_is_private_and_created_once(server):
    first = server.github.create_repository("app", "rse-1-1")
    assert server.github.create_repository("app", "rse-1-1") == first
    assert first.full_name == "me/app"
    assert server.data["repos"]["me/app"]["private"] is True
    assert server.count("POST") == 1


def test_it_stops_if_the_name_is_taken(server):
    server.github.create_repository("app", "rse-1-1")
    with pytest.raises(GitHubError, match="already exists"):
        server.github.create_repository("app", "rse-2-1")
    assert server.count("POST") == 1


def test_it_stops_if_the_repository_became_public(server):
    server.github.create_repository("app", "rse-1-1")
    repos = server.data["repos"]
    repos["me/app"]["private"] = False
    server.change(repos=repos)
    with pytest.raises(GitHubError, match="is public"):
        server.github.create_repository("app", "rse-1-1")


@pytest.mark.parametrize("name", ["", "../x", "a b", "-x", "a/b"])
def test_a_bad_name_is_refused_before_any_call(server, name):
    with pytest.raises(GitHubError, match="not a valid"):
        server.github.create_repository(name, "rse-1-1")
    assert server.data["calls"] == []


def test_a_failure_is_not_taken_for_a_missing_repository(server):
    server.change(down=True)
    with pytest.raises(GitHubError, match="502"):
        server.github.create_repository("app", "rse-1-1")


def existing(**values):
    url = "https://github.com/team/app.git"
    answer = {"full_name": "team/app", "clone_url": url, "default_branch": "dev", "private": False}
    return {"team/app": {**answer, "permissions": {"push": True}, **values}}


def test_an_existing_repository_is_found_and_not_changed(server):
    server.change(repos={**existing(), "me/app": existing()["team/app"]})
    found = server.github.find_repository("team/app")
    assert (found.full_name, found.default_branch, found.private) == ("team/app", "dev", False)
    server.github.find_repository("app")
    assert server.data["calls"][-1] == ["GET", "repos/me/app"]
    assert server.count("GET") == len(server.data["calls"])


@pytest.mark.parametrize(
    ("repos", "message"),
    [
        ({}, "was not found"),
        (existing(archived=True), "is archived"),
        (existing(permissions={"push": False}), "cannot write"),
    ],
)
def test_a_repository_that_cannot_be_used_is_refused(server, repos, message):
    server.change(repos=repos)
    with pytest.raises(GitHubError, match=message):
        server.github.find_repository("team/app")


def test_a_branch_is_created_once_and_never_moved(server):
    for commit in ("abc", "def"):
        server.github.create_branch("me/app", "feature/rse-1-1", commit)
    (branch,) = server.data["refs"].values()
    assert branch == {"ref": "refs/heads/feature/rse-1-1", "object": {"sha": "abc"}}
    assert server.count("POST") == 1


def test_a_branch_is_not_created_without_permission(server):
    server.blocked = "create_branch"
    with pytest.raises(AccessError):
        server.github.create_branch("me/app", "feature/rse-1-1", "abc")
    assert server.data["refs"] == {}


def open_part(server, base="feature/rse-1-1"):
    return server.github.open_pull_request("me/app", "feat/rse-2-part-1", base, "Title", "Body")


def test_a_part_is_merged_once_into_the_branch_of_the_feature(server):
    number = open_part(server).number
    for _ in range(2):
        found = server.github.merge_part("me/app", number, "abc", "feature/rse-1-1")
        assert found.state == "merged"
    assert server.count("PUT") == 1


@pytest.mark.parametrize(
    ("base", "branch", "default"),
    [
        ("main", "main", "main"),
        ("main", "feature/rse-1-1", "main"),
        ("develop", "develop", "main"),
        ("feature/other", "feature/rse-1-1", "main"),
        ("feature/rse-1-1", "feature/rse-1-1", "feature/rse-1-1"),
    ],
)
def test_nothing_is_merged_outside_the_branch_of_the_feature(server, base, branch, default):
    number = open_part(server, base).number
    server.change(default=default)
    with pytest.raises(GitHubError, match="only merges"):
        server.github.merge_part("me/app", number, "abc", branch)
    assert server.count("PUT") == 0


def test_a_commit_that_was_not_checked_is_not_merged(server):
    number = open_part(server).number
    with pytest.raises(GitHubError, match="modified"):
        server.github.merge_part("me/app", number, "old", "feature/rse-1-1")


def test_the_merge_of_a_part_has_its_own_rule(server):
    """Who blocks every merge in the chat can still let the script gather the parts."""
    (manifest,) = [item for item in manifests.load() if item.name == "github"]
    assert "git_merge_part" in manifest.actions["write"]
    assert "merge_pull_request" in manifest.actions["delete"]
    number = open_part(server).number
    server.blocked = "git_merge_part"
    with pytest.raises(AccessError):
        server.github.merge_part("me/app", number, "abc", "feature/rse-1-1")
    assert server.count("PUT") == 0


def open_one(server, branch="feat/x"):
    return server.github.open_pull_request("me/app", branch, "main", "Title", "Body")


def test_a_branch_gets_one_pull_request(server):
    first = open_one(server)
    assert open_one(server) == first
    assert open_one(server, "feat/y").number == 2
    assert server.count("POST") == 2


@pytest.mark.parametrize(
    ("changes", "state"),
    [
        ({"state": "open"}, "open"),
        ({"state": "closed"}, "closed"),
        ({"state": "closed", "merged_at": "2027-01-01T00:00:00Z"}, "merged"),
    ],
)
def test_merged_is_not_the_same_as_closed(server, changes, state):
    opened = open_one(server)
    pulls = server.data["pulls"]
    pulls[0].update(changes)
    server.change(pulls=pulls)
    assert server.github.pull_request("me/app", opened.number).state == state
    assert open_one(server).state == state


def test_the_details_have_the_checks(server):
    found = server.github.details("me/app", open_one(server).number)
    assert (found.title, found.body) == ("Title", "Body")
    assert found.checks == {"lint": "failure", "tests": "in_progress"}


def test_a_missing_program_is_reported():
    with pytest.raises(GitHubError, match="was not found"):
        GitHub("/nowhere/gh", lambda service, action: None).pull_request("me/app", 1)


def test_every_call_is_checked_first(server):
    server.github.create_repository("app", "rse-1-1")
    server.github.create_branch("me/app", "feature/rse-1-1", "abc")
    server.github.pull_request("me/app", open_one(server).number)
    assert len(server.checked) == len(server.data["calls"])
    used = {("github", action) for action in server.checked}
    assert used == {need for need in (*NEEDS, *CREATES, *MERGES) if not need[1].startswith("git_")}


def test_what_is_blocked_does_not_reach_github(server):
    server.blocked = "create_pull_request"
    with pytest.raises(AccessError):
        open_one(server)
    assert server.count("POST") == 0


def test_without_a_rule_github_is_not_called(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    with pytest.raises(AccessError, match="nagare configure"):
        GitHub("/nowhere/gh").pull_request("me/app", 1)
