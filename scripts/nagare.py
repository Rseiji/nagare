#!/usr/bin/env python3
"""The Nagare command. Run it with --help to see what it does."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adapters import configure, setup
from adapters.claude_code import InstallError
from adapters.claude_hooks import HooksError
from adapters.manifests import ManifestError
from workflows import example
from workflows.add_feature import workflow as add_feature
from workflows.bugfix import workflow as bugfix
from workflows.engine import (
    board_factory,
    config,
    flow,
    gate,
    git,
    mcp,
    progress,
    results,
    review,
    roster,
    state,
)
from workflows.engine import verify as verifier
from workflows.engine.agent import Agent, AgentError
from workflows.engine.claude import ClaudeAgent
from workflows.engine.config import SettingsError
from workflows.engine.flow import FlowError, Workflow
from workflows.engine.gate import AccessError, NeedsApproval
from workflows.engine.git import GitError
from workflows.engine.github import GitHub, GitHubError
from workflows.engine.mcp import McpError
from workflows.engine.state import Run, StateError
from workflows.new_feature import spec as spec_format
from workflows.new_feature import workflow as new_feature

WORKFLOWS: dict[str, tuple[Workflow, Agent]] = {
    "new-feature": (new_feature.WORKFLOW, ClaudeAgent()),
    "add-feature": (add_feature.WORKFLOW, ClaudeAgent()),
    "bugfix": (bugfix.WORKFLOW, ClaudeAgent()),
    "example": (example.WORKFLOW, example.AGENT),
}

ERRORS = (
    StateError,
    FlowError,
    McpError,
    SettingsError,
    InstallError,
    HooksError,
    ManifestError,
    AccessError,
    GitError,
    GitHubError,
    AgentError,
)


NO_AUTHOR = "Without --author-model, this only guarantees a separate call, not another model."


def main(arguments: list[str] | None = None) -> int:
    progress.never_crash(sys.stdout)
    options = _parser().parse_args(arguments)
    try:
        return options.command(options)
    except ERRORS as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nInterrupted. Run the same command to try again.", file=sys.stderr)
        return 130


def install(options: argparse.Namespace) -> int:
    setup.install(options.windows)
    return 0


def update(options: argparse.Namespace) -> int:
    setup.update(options.source)
    return 0


def configure_access(options: argparse.Namespace) -> int:
    configure.run()
    return 0


def act(options: argparse.Namespace) -> int:
    """One action in a service, asked by the chat or by the user."""
    try:
        with gate.approve([gate.ANY] if options.approved else []):
            print(options.action(options))
    except NeedsApproval as error:
        raise AccessError(f"{error} After a yes, run it again with --approved.") from error
    return 0


def _board_show(options: argparse.Namespace) -> str:
    service = board_factory.connect()
    card = service.card(options.card)
    text = f"{card.code}  {card.state}  {card.title}\n{card.url}\n\n{card.description}".rstrip()
    return "\n\n".join([text, *(f"--- Comment\n{body}" for body in service.comments(card))])


def _board_search(options: argparse.Namespace) -> str:
    found = board_factory.connect().search(options.text)
    lines = [f"{item.code}  {item.state}  {item.title}" for item in found]
    return "\n".join(lines) or "Nothing was found."


def _board_create(options: argparse.Namespace) -> str:
    text = _read(options.text_file).strip()
    card = board_factory.connect().create(options.project, options.title, text)
    return f"{card.code} is in {card.state}: {card.url}"


def _board_edit(options: argparse.Namespace) -> str:
    text = _text(options.text_file) if options.text_file else None
    if not options.title and not text:
        raise StateError("Use --title, --text-file or both.")
    service = board_factory.connect()
    card = service.edit(service.card(options.card), options.title, text)
    return f"{card.code} was changed: {card.url}"


def _board_move(options: argparse.Namespace) -> str:
    service = board_factory.connect()
    card = service.move(service.card(options.card), options.state)
    return f"{card.code} is in {card.state}."


def _board_comment(options: argparse.Namespace) -> str:
    text = _text(options.text_file)
    service = board_factory.connect()
    card = service.card(options.card)
    # The same text goes to a card only once, so it is safe to try again.
    service.comment(card, "board", text, text)
    return f"The comment is in {card.code}: {card.url}"


def _code_push(options: argparse.Namespace) -> str:
    branch, name = git.current_branch(options.folder), git.github_name(options.folder)
    git.push(options.folder, branch, own_hooks=True)
    return f"{branch} is in {name}."


def _code_open(options: argparse.Namespace) -> str:
    text = _text(options.text_file)
    branch, name = git.current_branch(options.folder), git.github_name(options.folder)
    service = GitHub()
    repository = service.find_repository(name)
    base = options.base or repository.default_branch
    if branch == base:
        raise StateError(f"This folder is in {base}. Move to the branch of the change first.")
    pull = service.open_pull_request(repository.full_name, branch, base, options.title, text)
    return f"The pull request {pull.number} of {branch} is {pull.state}: {pull.url}"


def _code_show(options: argparse.Namespace) -> str:
    name, service = git.github_name(options.folder), GitHub()
    pull = service.pull_request(name, options.number)
    details = service.details(name, options.number)
    checks = [f"  {check}: {result}" for check, result in details.checks.items()] or ["  none"]
    lines = [f"{pull.number}  {pull.state}  {details.title}", pull.url, "Checks:", *checks]
    return "\n".join([*lines, "", details.body]).rstrip()


def login(options: argparse.Namespace) -> int:
    board = board_factory.provider()
    board.access().log_in(_show_login)
    print(f"{board.title} is connected.")
    return 0


def _show_login(address: str) -> None:
    opened = mcp.open_browser(address)
    print(
        "Approve the access in your browser. " + ("If it did not open, use" if opened else "Open")
    )
    print(f"this address on this computer, in the next 5 minutes:\n\n{address}\n", flush=True)


def start(options: argparse.Namespace) -> int:
    workflow, _ = WORKFLOWS[options.workflow]
    spec = _read(options.spec)
    workflow.check(spec, options.repository)
    roster.load(config.load()).refuse_without_reviewer(workflow.authors, options.author_model)
    gate.refuse_blocked(workflow.needs())
    run = state.create_run(
        workflow.name,
        options.card,
        spec,
        flow.first_step(workflow),
        options.repository,
        options.author_model,
    )
    print(f"Created {run.id} in {run.path}")
    if not options.author_model and any(
        step.name == review.SPEC_STEP for step in workflow.steps({})
    ):
        print(NO_AUTHOR)
    _show(run)
    return 0


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise StateError(f"{path} cannot be read: {error}") from error


def _text(path: Path) -> str:
    text = _read(path).strip()
    if not text:
        raise StateError(f"{path} is empty.")
    return text


def next_step(options: argparse.Namespace) -> int:
    with state.open_run(_run_id(options.run)) as run:
        _advance(run)
        _show(run)
        return 1 if run.data["status"] == "error" else 0


def run_steps(options: argparse.Namespace) -> int:
    with state.open_run(_run_id(options.run)) as run:
        _advance(run)
        while run.data["status"] == "ready":
            _advance(run)
        _show(run)
        return 1 if run.data["status"] == "error" else 0


def answer(options: argparse.Namespace) -> int:
    with state.open_run(options.run) as run:
        workflow, _ = _workflow(run)
        note = _read(options.note_file).strip() if options.note_file else options.note
        flow.answer(run, workflow, options.choice, note, _limits())
        print(f"Recorded: {options.choice}")
        _show(run)
    return 0


def revise(options: argparse.Namespace) -> int:
    with state.open_run(options.run) as run:
        workflow, _ = _workflow(run)
        text = _read(options.spec)
        workflow.check(text, run.data["repository"])
        roster.load(config.load()).refuse_without_reviewer((), options.author_model)
        review.revise(run, text, _read(options.answers), options.author_model)
        print("Received. The reviewer reads it in the next step, and the user still approves it.")
        if not run.data["author_model"]:
            print(NO_AUTHOR)
        _show(run)
    return 0


def verify(options: argparse.Namespace) -> int:
    kind, document = options.type, _text(options.file)
    attachments = _attachments(options)
    if kind in ("spec", "bug-report"):
        # What the script can check alone is free, so it comes first.
        try:
            spec_format.parse(document)
        except spec_format.SpecError as error:
            raise StateError(str(error)) from error
    data = config.load()
    reviewer = roster.load(data).reviewer(options.author_model)
    if not options.author_model:
        print(NO_AUTHOR)
    print(f"{reviewer.name} ({reviewer.model}) is reading {options.file.name}.", flush=True)
    done = verifier.verify(
        ClaudeAgent(),
        reviewer,
        new_feature.skill("nagare-verify"),
        kind,
        document,
        attachments,
        config.limits(data).budget_usd,
        options.author_model,
        options.project,
    )
    print(f"\n{verifier.describe(done)}")
    return 1 if done.count("grave") or done.count("user_decision") else 0


def _attachments(options: argparse.Namespace) -> dict[str, str]:
    """What the reviewer needs besides the document, which depends on its type."""
    kind, feature = options.type, options.type in ("design", "split")
    if (kind == "split") != bool(options.design):
        raise StateError("Use --design with the type 'split', and only with it.")
    if options.decisions and not feature:
        raise StateError("Use --decisions only with the types 'design' and 'split'.")
    found = {"The approved spec" if feature else "The original request": _text(options.request)}
    if options.decisions:
        found["What the user decided"] = _text(options.decisions)
    if options.design:
        found["The chosen design"] = _text(options.design)
    return found


def status(options: argparse.Namespace) -> int:
    if options.run:
        _show(state.load_run(options.run))
        return 0
    runs = state.list_runs()
    if not runs:
        print("There are no runs.")
    for run in runs:
        print(f"{run.id}  {_status(run)}  {run.data['step'] or ''}".rstrip())
    return 0


def agents(options: argparse.Namespace) -> int:
    if options.results:
        return _agents_results()
    line = "{:<11}{:<9}{:<22}{:<20}{:<20}{}"
    print(line.format("Task", "Level", "Agent", "Model", "2nd correction", "From"))
    table = roster.load(config.load())
    for row in [*table.rows(), *table.reviewers()]:
        origin = "yours" if row.changed else "Nagare"
        print(
            line.format(
                row.task,
                row.level or "-",
                row.agent.name,
                row.agent.model,
                row.second.model,
                origin,
            )
        )
    print("\nverify: the first one with another model than who wrote the document.")
    print(f"To change it: {_settings_file()}")
    return 0


def _agents_results() -> int:
    line = "{:<11}{:<9}{:<12}{:<20}{:>6}{:>12}{:>12}{:>10}"
    for title, runs in (
        ("Your projects", results.of_projects()),
        ("Benchmark", results.of_benchmarks()),
    ):
        rows = results.rows(runs)
        print(f"{title}:" if rows else f"{title}: nothing to show yet.")
        if rows:
            names = ("Task", "Level", "Agent", "Model", "Times", "Right", "Cost", "Time")
            print(line.format(*names))
        for row in rows:
            print(
                line.format(
                    row.task,
                    row.level or "-",
                    row.agent,
                    row.model,
                    row.times,
                    f"{row.right} ({row.right / row.times:.0%})",
                    f"US$ {row.cost_usd:.2f}",
                    f"{row.minutes:.1f} min",
                )
            )
        old = results.without_tasks(runs)
        if old:
            print(f"Older runs left out, because they did not save the task of each agent: {old}.")
        print()
    print("Right: no check asked for a correction. Cost and time: the average, with corrections.")
    print("With few times, a difference says little.")
    return 0


def settings(options: argparse.Namespace) -> int:
    data = config.load()
    # It also checks the table, which is not checked with the rest.
    roster.load(data)
    rows = config.rows(data)
    width = max(len(place) for place, _, _ in rows)
    for place, value, changed in rows:
        print(f"{place:<{width}}  {'yours ' if changed else 'Nagare'}  {value}")
    print(f"\nTo change them: {_settings_file()}")
    print("For `access`, use `nagare configure`, which also writes the hooks.")
    waiting = setup.without_rules()
    if waiting:
        print(f"The access rules of {', '.join(waiting)} are not in use. Run `nagare configure`.")
    return 0


def _settings_file() -> str:
    path = config.user_file()
    return f"{path}{'' if path.exists() else ' (it does not exist)'}"


def _limits() -> config.Limits:
    return config.limits(config.load())


def benchmark(options: argparse.Namespace) -> int:
    try:
        from benchmarks import reviewers, runner
    except ModuleNotFoundError as error:
        raise InstallError(
            "The benchmark is not installed. Run scripts/nagare.py in the repository."
        ) from error
    what = "cases" if options.documents else "projects"
    known = {
        item.name: item for item in (reviewers.cases() if options.documents else runner.projects())
    }
    unknown = [name for name in options.projects if name not in known]
    if unknown:
        raise FlowError(f"There is no {', '.join(unknown)}. The {what} are: {', '.join(known)}.")
    if options.documents and options.times != 1:
        raise FlowError("--documents reads each document once. Leave --times out.")
    chosen = [known[name] for name in dict.fromkeys(options.projects)] or list(known.values())
    table, agents = None, runner.DEFAULT
    if options.agents:
        table = roster.load(config.load(options.agents), options.agents)
        changed = [
            f"{' '.join(filter(None, (row.task, row.level)))}: {row.agent.model}"
            for row in table.rows()
            if row.changed
        ]
        agents = f"{options.agents.name} ({', '.join(changed) or 'the same as the defaults'})"
    version = setup.describe(setup.version(setup.ROOT))
    if options.documents:
        members = [row.agent for row in (table or roster.load()).reviewers()]
        skill = new_feature.skill("nagare-verify")
        folder, rows, errors = reviewers.measure(
            chosen, members, skill, options.jobs, version, ClaudeAgent()
        )
        text = reviewers.report(rows, version)
        (folder / "report.md").write_text(text, encoding="utf-8")
        print("\n" + text.split("\n## ")[0].strip())
        for error in errors:
            print(f"It stopped early. {error}", file=sys.stderr)
        print(f"The answers are in {folder}")
        return 1 if errors else 0
    folder, results = runner.run_all(
        chosen, options.times, options.jobs, version, ClaudeAgent(), table, agents
    )
    text = runner.report(folder, results, version)
    (folder / "report.txt").write_text(text + "\n", encoding="utf-8")
    print(f"\n{text}")
    return 0 if all(result["verdict"] == runner.PASSED for result in results) else 1


def _positive(text: str) -> int:
    if not text.isdecimal() or int(text) < 1:
        raise argparse.ArgumentTypeError("use 1 or more")
    return int(text)


def _run_id(given: str | None) -> str:
    """Use the given run, or the only one that is not finished."""
    if given:
        return given
    active = [run.id for run in state.list_runs() if run.data["status"] not in state.FINISHED]
    if len(active) == 1:
        return active[0]
    if not active:
        raise StateError("There is no unfinished run.")
    raise StateError(f"Say which run: {', '.join(active)}.")


def _workflow(run: Run) -> tuple[Workflow, Agent]:
    name = run.data["workflow"]
    if name not in WORKFLOWS:
        raise FlowError(f"The workflow '{name}' does not exist.")
    return WORKFLOWS[name]


def _advance(run: Run) -> None:
    workflow, agent = _workflow(run)
    place = flow.position(run, workflow)
    # Read again in each step, and before it starts, so a mistake in the file spends nothing.
    data = config.load()
    table, limits = roster.load(data), config.limits(data)
    before = len(run.data["history"])
    if run.data["status"] not in (*state.FINISHED, "waiting") and place:
        print(progress.started(run, workflow), flush=True)
    flow.advance(run, workflow, agent, table, limits)
    for message in progress.ended(run, workflow, place.step.title, before):
        print(message, flush=True)


def _status(run: Run) -> str:
    if run.data["running"]:
        return "running" if state.is_locked(run) else "interrupted"
    return run.data["status"]


def _show(run: Run) -> None:
    data = run.data
    workflow = None if data["status"] in state.FINISHED else _workflow(run)[0]
    print(f"\n{progress.status(run, workflow, _status(run))}")
    if data["message"]:
        print(f"Message: {data['message']}")
    if data["question"]:
        print(f"\n{data['question']['text']}\n")
        for choice, meaning in data["question"]["options"].items():
            print(f"  nagare answer {run.id} {choice}  ({meaning})")
    if data["calls"]:
        total = {
            kind: sum(call[f"{kind}_tokens"] for call in data["calls"])
            for kind in ("input", "cached", "output")
        }
        print(
            f"Agents: {len(data['calls'])} calls, {total['input']} tokens in, "
            f"{total['cached']} from cache, {total['output']} out, "
            f"about US$ {flow.spent(run):.2f} of {flow.budget(run, _limits()):.2f}"
        )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="nagare", description="A personal software factory.")
    commands = parser.add_subparsers(required=True, metavar="command")

    command = commands.add_parser("install", help="install this copy of the repository")
    command.add_argument(
        "--windows",
        action="store_true",
        help="from WSL, also install for Claude Code on Windows. Updates remember it",
    )
    command.set_defaults(command=install)

    command = commands.add_parser("update", help="install the newest version, from GitHub")
    command.add_argument(
        "--from",
        dest="source",
        type=Path,
        metavar="folder",
        help="use a folder with the repository instead, such as to try something before a merge",
    )
    command.set_defaults(command=update)

    command = commands.add_parser(
        "configure", help="choose what is allowed in each service (only in a terminal)"
    )
    command.set_defaults(command=configure_access)

    _add_board(commands.add_parser("board", help="find, show, create, edit or move a card"))
    _add_code(commands.add_parser("code", help="send a branch, and open or show a pull request"))

    command = commands.add_parser("login", help="connect Nagare to the board, in the browser")
    command.set_defaults(command=login)

    command = commands.add_parser("start", help="create a run from a card and a spec")
    command.add_argument("card", help="card code, such as RSE-16")
    command.add_argument("--spec", type=Path, required=True, help="file with the spec")
    command.add_argument("--workflow", choices=WORKFLOWS, required=True)
    command.add_argument("--repository", help="the new one, or the one that already exists")
    _add_author(command)
    command.set_defaults(command=start)

    command = commands.add_parser("next", help="run one step and stop")
    command.add_argument("run", nargs="?", help="may be left out if only one is unfinished")
    command.set_defaults(command=next_step)

    command = commands.add_parser("run", help="run steps until the end or until you are needed")
    command.add_argument("run", nargs="?", help="may be left out if only one is unfinished")
    command.set_defaults(command=run_steps)

    command = commands.add_parser("answer", help="record a decision made by the user")
    command.add_argument("run")
    command.add_argument("choice")
    notes = command.add_mutually_exclusive_group()
    notes.add_argument("--note", help="a reason or an instruction")
    notes.add_argument("--note-file", type=Path, help="the same, read from a file")
    command.set_defaults(command=answer)

    command = commands.add_parser(
        "revise", help="send the spec again, after the reviewer found problems in it"
    )
    command.add_argument("run")
    command.add_argument("--spec", type=Path, required=True, help="file with the whole new spec")
    command.add_argument(
        "--answers",
        type=Path,
        required=True,
        help="file with one line for each problem, such as '1. corrected: what changed' or "
        "'2. disagree: the reason'",
    )
    _add_author(command)
    command.set_defaults(command=revise)

    command = commands.add_parser(
        "verify", help="ask another agent for mistakes in a document (uses the subscription)"
    )
    command.add_argument("file", type=Path, help="the document")
    command.add_argument("--type", choices=verifier.KINDS, required=True)
    command.add_argument(
        "--request",
        type=Path,
        required=True,
        help="file with what was asked. For a design or a split, the approved spec",
    )
    _add_author(command)
    command.add_argument(
        "--project", type=Path, metavar="folder", help="its repository. Only commits are seen"
    )
    command.add_argument("--design", type=Path, help="file with the chosen design, for a split")
    command.add_argument(
        "--decisions", type=Path, help="file with what the user decided, for a design or a split"
    )
    command.set_defaults(command=verify)

    command = commands.add_parser("status", help="show a run, or list all of them")
    command.add_argument("run", nargs="?")
    command.set_defaults(command=status)

    command = commands.add_parser("agents", help="show which agent does each kind of task")
    command.add_argument(
        "--results", action="store_true", help="show how each one did in the runs that ended"
    )
    command.set_defaults(command=agents)

    command = commands.add_parser("settings", help="show every setting, and which ones are yours")
    command.set_defaults(command=settings)

    command = commands.add_parser(
        "benchmark", help="try Nagare on small projects, with real agents (uses the subscription)"
    )
    command.add_argument("projects", nargs="*", metavar="project", help="all of them, if left out")
    command.add_argument("--times", type=_positive, default=1, help="how often to run each one")
    command.add_argument("--jobs", type=_positive, default=3, help="how many at the same time")
    command.add_argument(
        "--agents",
        type=Path,
        metavar="file",
        help="try the `agents` and `tasks` of this file, in the format of the settings",
    )
    command.add_argument(
        "--documents",
        action="store_true",
        help="measure the reviewers of documents instead, with the cases given or with all",
    )
    command.set_defaults(command=benchmark)
    return parser


def _add_author(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--author-model", metavar="model", help="who wrote it, so the reviewer uses another one"
    )


def _add_board(parser: argparse.ArgumentParser) -> None:
    actions = parser.add_subparsers(required=True, metavar="action")
    show = actions.add_parser("show", help="show a card")
    show.set_defaults(action=_board_show)
    move = actions.add_parser("move", help="put a card in another state")
    move.set_defaults(action=_board_move)
    comment = actions.add_parser("comment", help="comment on a card")
    comment.set_defaults(action=_board_comment)
    search = actions.add_parser("search", help="find cards by words")
    search.set_defaults(action=_board_search)
    search.add_argument("text", help="a few words")
    create = actions.add_parser("create", help="create a card")
    create.set_defaults(action=_board_create)
    create.add_argument("title")
    create.add_argument("--project", required=True, help="the exact name of the project")
    edit = actions.add_parser("edit", help="change the title or the whole text of a card")
    edit.set_defaults(action=_board_edit)
    edit.add_argument("--title")
    edit.add_argument("--text-file", type=Path, help="file with the new text, which replaces it")
    for command in (show, move, comment, edit):
        command.add_argument("card", help="card code, such as RSE-16")
    for command in (comment, create):
        command.add_argument("--text-file", type=Path, required=True, help="file with the text")
    move.add_argument("state", help="a state of the board, such as 'In Review'")
    _add_approval(actions)


def _add_code(parser: argparse.ArgumentParser) -> None:
    actions = parser.add_subparsers(required=True, metavar="action")
    push = actions.add_parser("push", help="send the branch of the folder. It never forces")
    push.set_defaults(action=_code_push)
    opened = actions.add_parser("open-pr", help="open a pull request for the branch, already sent")
    opened.set_defaults(action=_code_open)
    opened.add_argument("title")
    opened.add_argument("--text-file", type=Path, required=True, help="file with the text")
    opened.add_argument("--base", help="the main branch of the repository, if left out")
    show = actions.add_parser("show-pr", help="show a pull request and its checks")
    show.set_defaults(action=_code_show)
    show.add_argument("number", type=_positive)
    for command in (push, opened, show):
        command.add_argument(
            "--folder", type=Path, default=Path(), help="the repository, if it is not this folder"
        )
    _add_approval(actions)


def _add_approval(actions: argparse._SubParsersAction) -> None:
    for command in actions.choices.values():
        command.add_argument(
            "--approved",
            action="store_true",
            help="the user approved this action. Claude Code asks for a click",
        )
        command.set_defaults(command=act)


if __name__ == "__main__":
    sys.exit(main())
