"""GitHub and the board without the real services, for the tests and for the benchmark."""

import subprocess

from workflows.engine.board import Card, Stage
from workflows.engine.github import GitHubError, PullRequest, Repository


class FakeBoard:
    """Keeps the cards in memory. Each new card gets the next code."""

    def __init__(self, description="Quero contar palavras.", code="RSE-1", title="Contador"):
        self.feature = code
        self.cards = {code: Card("id", code, title, description, "Todo", "url")}
        self.created = {}
        self.comments = {}
        self.moves = []

    @property
    def saved(self):
        return self.cards[self.feature]

    @property
    def states(self):
        """The states of the feature, without repetition in a row."""
        states = [state for code, state in self.moves if code == self.feature]
        return [state for i, state in enumerate(states) if i == 0 or state != states[i - 1]]

    def card(self, code):
        return self.cards[code.upper()]

    def _change(self, card, **values):
        self.cards[card.code] = Card(**{**self.cards[card.code].__dict__, **values})
        return self.cards[card.code]

    def describe(self, card, description):
        return self._change(card, description=description)

    def move(self, card, state):
        state = state.value if isinstance(state, Stage) else state
        self.moves.append((card.code, state))
        return self._change(card, state=state)

    def comment(self, card, run_id, name, body):
        self.comments[run_id, name] = (card.code, body)

    def create_subtask(self, parent, run_id, name, title, description):
        key = (run_id, name)
        if key not in self.created:
            team, number = self.feature.split("-")
            code = f"{team}-{int(number) + len(self.cards)}"
            self.created[key] = code
            self.cards[code] = Card(code, code, title, description, "Backlog", "url")
        return self.cards[self.created[key]]


class FakeGitHub:
    """Keeps the repository in a folder, so git works for real."""

    def __init__(self, folder):
        self.remote = folder / "remote.git"
        self.owner = None
        self.private = True
        self.default = "main"
        self.pulls = []
        self.refuses_merge = ""

    def _git(self, *arguments):
        done = subprocess.run(
            ["git", "-C", str(self.remote), *arguments], check=True, capture_output=True, text=True
        )
        return done.stdout.strip()

    def create_repository(self, name, run_id):
        if self.owner is None:
            self.owner = run_id
            subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.remote], check=True)
            tree = self._git("write-tree")
            self._git("update-ref", "refs/heads/main", self._git("commit-tree", tree, "-m", "new"))
        elif self.owner != run_id:
            raise GitHubError("already exists")
        return Repository(f"me/{name}", str(self.remote), "main")

    def find_repository(self, name):
        if self.owner is None:
            raise GitHubError("was not found")
        return Repository(f"me/{name}", str(self.remote), self.default, self.private)

    def rename_main(self, name):
        """For a project that gives another name to its main branch."""
        self._git("branch", "-m", self.default, name)
        self.default = name

    def create_branch(self, repository, branch, commit):
        if not self._git("for-each-ref", f"refs/heads/{branch}"):
            self._git("update-ref", f"refs/heads/{branch}", commit)

    def open_pull_request(self, repository, branch, base, title, body, commit=None):
        found = [pull for pull in self.pulls if pull["branch"] == branch]
        newest = found[-1] if found else None
        if not newest or (newest["state"] == "merged" and commit and newest["commit"] != commit):
            newest = {"branch": branch, "base": base, "title": title, "body": body}
            newest["state"] = "open"
            self.pulls.append(newest)
        newest["commit"] = commit
        number = max(i for i, pull in enumerate(self.pulls, start=1) if pull is newest)
        return self.pull_request(repository, number)

    def pull_request(self, repository, number):
        return PullRequest(number, f"url/{number}", self.pulls[number - 1]["state"])

    def merge_part(self, repository, number, commit, branch):
        pull = self.pulls[number - 1]
        if self.refuses_merge:
            raise GitHubError(self.refuses_merge)
        assert pull["base"] == branch != self.default
        assert self._git("rev-parse", pull["branch"]) == commit
        self.merge(number=number)
        return self.pull_request(repository, number)

    def merge(self, squash=False, number=0):
        """What the user does on GitHub with the newest pull request."""
        pull = self.pulls[number - 1]
        base, branch = pull["base"], pull["branch"]
        tree = self._git("merge-tree", "--write-tree", base, branch)
        parents = ["-p", base] if squash else ["-p", base, "-p", branch]
        commit = self._git("commit-tree", tree, *parents, "-m", pull["title"])
        self._git("update-ref", f"refs/heads/{base}", commit)
        pull["state"] = "merged"

    def files(self, branch="main"):
        return self._git("ls-tree", "-r", "--name-only", branch).splitlines()
