"""What the script does on GitHub, through the user's own `gh` login.

Each action first looks for what it would create, so repeating it is safe. There
is no way here to delete, to merge or to make a repository public.
"""

import json
import re
import subprocess
from dataclasses import dataclass
from typing import Any, Literal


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


class GitHub:
    def __init__(self, program: str = "gh"):
        self._program = program

    def create_repository(self, name: str, run_id: str) -> Repository:
        """Create a private repository, or return the one this run already created."""
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", name):
            raise GitHubError(f"'{name}' is not a valid repository name.")
        owner = self._call("GET", "user")["login"]
        # The description tells our repository from another one with the same name.
        description = f"Created by Nagare in the run {run_id}"
        found = self._call("GET", f"repos/{owner}/{name}", missing_is_none=True)
        if found is None:
            found = self._call(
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
            name = f"{self._call('GET', 'user')['login']}/{name}"
        found = self._call("GET", f"repos/{name}", missing_is_none=True)
        if found is None:
            raise GitHubError(f"{name} was not found on GitHub, or you cannot see it.")
        if found.get("archived"):
            raise GitHubError(f"{found['full_name']} is archived, so nothing can be sent to it.")
        if not found.get("permissions", {}).get("push"):
            raise GitHubError(f"You cannot write to {found['full_name']}.")
        return Repository(
            found["full_name"], found["clone_url"], found["default_branch"], found["private"]
        )

    def open_pull_request(
        self, repository: str, branch: str, base: str, title: str, body: str
    ) -> PullRequest:
        """Open a pull request, or return the newest one of the branch, even if closed."""
        owner = repository.split("/")[0]
        found = self._call("GET", f"repos/{repository}/pulls?state=all&head={owner}:{branch}")
        if found:
            return _pull_request(max(found, key=lambda pull: pull["number"]))
        created = self._call(
            "POST",
            f"repos/{repository}/pulls",
            {"title": title, "head": branch, "base": base, "body": body},
        )
        return _pull_request(created)

    def pull_request(self, repository: str, number: int) -> PullRequest:
        return _pull_request(self._call("GET", f"repos/{repository}/pulls/{number}"))

    def _call(
        self,
        method: str,
        path: str,
        data: dict[str, Any] | None = None,
        missing_is_none: bool = False,
    ) -> Any:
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
