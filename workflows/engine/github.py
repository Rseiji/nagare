"""What the script does on GitHub, through the user's own `gh` login.

Each action first looks for what it would create, so repeating it is safe. The access
rules of the user are checked before every call. There is no way here to delete or to make a
repository public, and a merge only goes to the branch of a feature.
"""

import json
import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from workflows.engine import gate

NEEDS = tuple(
    ("github", action)
    for action in (
        "get_me",
        "search_repositories",
        "list_pull_requests",
        "pull_request_read",
        "create_pull_request",
        "list_branches",
        "create_branch",
        "git_fetch",
        "git_push",
    )
)
"""What every workflow uses, also in git.py. The names are the ones of GitHub's MCP server."""

CREATES = (("github", "create_repository"),)
MERGES = (("github", "git_merge_part"),)
"""Not the merge_pull_request of GitHub, which can reach any branch and has its own rule."""

FEATURE = "feature/"
"""How the name of the branch of a feature starts."""


class GitHubError(Exception):
    """GitHub refused the action or could not be reached."""


@dataclass(frozen=True)
class Repository:
    full_name: str
    clone_url: str
    default_branch: str
    private: bool = True


@dataclass(frozen=True)
class PullRequest:
    number: int
    url: str
    state: Literal["open", "merged", "closed"]


@dataclass(frozen=True)
class Details:
    """A pull request as a person wants to see it."""

    title: str
    body: str
    checks: dict[str, str]
    """The result of each check on GitHub, or where it is if it did not end."""


class GitHub:
    def __init__(self, program: str = "gh", check: Callable[[str, str], None] = gate.check):
        self._program = program
        self._check = check

    def create_repository(self, name: str, run_id: str) -> Repository:
        """Create a private repository, or return the one this run already created."""
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", name):
            raise GitHubError(f"'{name}' is not a valid repository name.")
        owner = self._call("get_me", "GET", "user")["login"]
        # The description tells our repository from another one with the same name.
        description = f"Created by Nagare in the run {run_id}"
        found = self._read_repository(f"{owner}/{name}")
        if found is None:
            found = self._call(
                "create_repository",
                "POST",
                "user/repos",
                # The first commit gives the first pull request a base.
                {"name": name, "private": True, "description": description, "auto_init": True},
            )
        elif found.get("description") != description:
            raise GitHubError(f"{owner}/{name} already exists and was not created by this run.")
        if not found["private"]:
            raise GitHubError(f"{found['full_name']} is public. The script only uses private ones.")
        return Repository(found["full_name"], found["clone_url"], found["default_branch"])

    def find_repository(self, name: str) -> Repository:
        """Find a repository where the user can write. Without an owner, it is the user's own."""
        if not re.fullmatch(r"([A-Za-z0-9-]+/)?[A-Za-z0-9._][A-Za-z0-9._-]{0,99}", name):
            raise GitHubError(f"'{name}' is not a valid repository name.")
        if "/" not in name:
            name = f"{self._call('get_me', 'GET', 'user')['login']}/{name}"
        found = self._read_repository(name)
        if found is None:
            raise GitHubError(f"{name} was not found on GitHub, or you cannot see it.")
        if found.get("archived"):
            raise GitHubError(f"{found['full_name']} is archived, so nothing can be sent to it.")
        if not found.get("permissions", {}).get("push"):
            raise GitHubError(f"You cannot write to {found['full_name']}.")
        return Repository(
            found["full_name"], found["clone_url"], found["default_branch"], found["private"]
        )

    def create_branch(self, repository: str, branch: str, commit: str) -> None:
        """Create a branch at a commit, or leave the one that exists as it is."""
        path = f"repos/{repository}/git"
        found = self._call(
            "list_branches", "GET", f"{path}/ref/heads/{branch}", missing_is_none=True
        )
        if found is None:
            data = {"ref": f"refs/heads/{branch}", "sha": commit}
            self._call("create_branch", "POST", f"{path}/refs", data)

    def open_pull_request(
        self,
        repository: str,
        branch: str,
        base: str,
        title: str,
        body: str,
        commit: str | None = None,
    ) -> PullRequest:
        """Open a pull request, or return the newest one of the branch, even if closed.

        With the newest `commit` of the branch, one that was merged without it does not count.
        """
        owner = repository.split("/")[0]
        pulls = f"repos/{repository}/pulls"
        query = f"?state=all&head={owner}:{branch}"
        found = self._call("list_pull_requests", "GET", pulls + query)
        newest = max(found, key=lambda pull: pull["number"]) if found else None
        if newest and not (newest["merged_at"] and commit and newest["head"]["sha"] != commit):
            return _pull_request(newest)
        created = self._call(
            "create_pull_request",
            "POST",
            pulls,
            {"title": title, "head": branch, "base": base, "body": body},
        )
        return _pull_request(created)

    def pull_request(self, repository: str, number: int) -> PullRequest:
        path = f"repos/{repository}/pulls/{number}"
        return _pull_request(self._call("pull_request_read", "GET", path))

    def merge_part(self, repository: str, number: int, commit: str, branch: str) -> PullRequest:
        """Merge a pull request into the branch of a feature, and nowhere else.

        GitHub refuses it if its newest commit is not this one, which the script checked.
        """
        path = f"repos/{repository}/pulls/{number}"
        found = self._call("pull_request_read", "GET", path)
        base = found["base"]
        if (
            not branch.startswith(FEATURE)
            or base["ref"] != branch
            or base["repo"]["default_branch"] == branch
        ):
            raise GitHubError(
                f"The pull request {number} goes to '{base['ref']}', and the script only merges "
                "into the branch of the feature."
            )
        if not found.get("merged_at"):
            data = {"sha": commit, "merge_method": "merge"}
            self._call("git_merge_part", "PUT", f"{path}/merge", data)
        return self.pull_request(repository, number)

    def details(self, repository: str, number: int) -> Details:
        data = self._call("pull_request_read", "GET", f"repos/{repository}/pulls/{number}")
        path = f"repos/{repository}/commits/{data['head']['sha']}/check-runs?per_page=100"
        found = self._call("pull_request_read", "GET", path)["check_runs"]
        checks = {run["name"]: run["conclusion"] or run["status"] for run in found}
        return Details(data["title"], data["body"] or "", checks)

    def _read_repository(self, name: str) -> Any:
        return self._call("search_repositories", "GET", f"repos/{name}", missing_is_none=True)

    def _call(
        self,
        action: str,
        method: str,
        path: str,
        data: dict[str, Any] | None = None,
        missing_is_none: bool = False,
    ) -> Any:
        self._check("github", action)
        arguments = [self._program, "api", "--method", method, path]
        if data is not None:
            arguments += ["--input", "-"]
        try:
            done = subprocess.run(
                arguments,
                input=json.dumps(data) if data is not None else "",
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
        except FileNotFoundError as error:
            raise GitHubError("'gh' was not found on this machine.") from error
        except subprocess.TimeoutExpired as error:
            raise GitHubError("GitHub took more than a minute to answer.") from error
        if done.returncode != 0:
            if missing_is_none and "(HTTP 404)" in done.stderr:
                return None
            raise GitHubError(f"{method} {path} failed: {done.stderr.strip()[-500:]}")
        try:
            return json.loads(done.stdout)
        except ValueError as error:
            raise GitHubError(f"{method} {path} gave an answer that is not JSON.") from error


def _pull_request(data: dict[str, Any]) -> PullRequest:
    state = "merged" if data.get("merged_at") else data["state"]
    return PullRequest(data["number"], data["html_url"], state)
