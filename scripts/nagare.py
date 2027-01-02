#!/usr/bin/env python3
"""The Nagare command. Run it with --help to see what it does."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adapters import setup
from adapters.claude_code import InstallError
from workflows import example
from workflows.add_feature import workflow as add_feature
from workflows.bugfix import workflow as bugfix
from workflows.engine import flow, linear, mcp, roster, state
from workflows.engine.agent import Agent
from workflows.engine.claude import ClaudeAgent
from workflows.engine.flow import FlowError, Workflow
from workflows.engine.mcp import McpError
from workflows.engine.roster import RosterError
from workflows.engine.state import Run, StateError
from workflows.new_feature import workflow as new_feature

WORKFLOWS: dict[str, tuple[Workflow, Agent]] = {
    "new-feature": (new_feature.WORKFLOW, ClaudeAgent()),
    "add-feature": (add_feature.WORKFLOW, ClaudeAgent()),
    "bugfix": (bugfix.WORKFLOW, ClaudeAgent()),
    "example": (example.WORKFLOW, example.AGENT),
}


def main(arguments: list[str] | None = None) -> int:
    options = _parser().parse_args(arguments)
    try:
        return options.command(options)
    except (StateError, FlowError, McpError, InstallError, RosterError) as error:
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


def login(options: argparse.Namespace) -> int:
    linear.access().log_in(_show_login)
    print("Linear is connected.")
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
    roster.load(roster.user_file())
    run = state.create_run(
        workflow.name, options.card, spec, flow.first_step(workflow), options.repository
    )
    print(f"Created {run.id} in {run.path}")
    _show(run)
    return 0


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise StateError(f"{path} cannot be read: {error}") from error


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
        flow.answer(run, workflow, options.choice, note)
        print(f"Recorded: {options.choice}")
        _show(run)
    return 0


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
    path = roster.user_file()
    line = "{:<11}{:<9}{:<12}{:<20}{:<20}{}"
    print(line.format("Task", "Level", "Agent", "Model", "2nd correction", "From"))
    for row in roster.load(path).rows():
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
    print(f"\nYour choices: {path}{'' if path.exists() else ' (it does not exist)'}")
    return 0


def benchmark(options: argparse.Namespace) -> int:
    try:
        from benchmarks import runner
    except ModuleNotFoundError as error:
        raise InstallError(
            "The benchmark is not installed. Run scripts/nagare.py in the repository."
        ) from error
    known = {project.name: project for project in runner.projects()}
    unknown = [name for name in options.projects if name not in known]
    if unknown:
        raise FlowError(f"There is no {', '.join(unknown)}. The projects are: {', '.join(known)}.")
    chosen = [known[name] for name in dict.fromkeys(options.projects)] or list(known.values())
    version = setup.describe(setup.version(setup.ROOT))
    folder, results = runner.run_all(chosen, options.times, options.jobs, version, ClaudeAgent())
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
    table = roster.load(roster.user_file())
    before = len(run.data["history"])
    if run.data["status"] not in (*state.FINISHED, "waiting") and place:
        print(f"[{place.number}/{place.total}] {place.step.title}: {place.step.description}")
        sys.stdout.flush()
    flow.advance(run, workflow, agent, table)
    for entry in run.data["history"][before:]:
        if entry["event"] == "interrupted":
            print("      It was interrupted before, so it ran again from the start.")
        if entry["event"] == "failed":
            print(f"      Failed: {entry['error']}")
        if entry["event"] == "finished" and entry.get("summary"):
            print(f"      {entry['summary']}")


def _status(run: Run) -> str:
    if run.data["running"]:
        return "running" if state.is_locked(run) else "interrupted"
    return run.data["status"]


def _show(run: Run) -> None:
    data = run.data
    print(f"\n{run.id}: {_status(run)}")
    if data["status"] not in state.FINISHED:
        place = flow.position(run, _workflow(run)[0])
        print(f"Step: [{place.number}/{place.total}] {place.step.title}")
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
            f"about US$ {flow.spent(run):.2f} of {flow.budget(run):.2f}"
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

    command = commands.add_parser("login", help="connect Nagare to Linear, in the browser")
    command.set_defaults(command=login)

    command = commands.add_parser("start", help="create a run from a card and a spec")
    command.add_argument("card", help="card code, such as RSE-16")
    command.add_argument("--spec", type=Path, required=True, help="file with the spec")
    command.add_argument("--workflow", choices=WORKFLOWS, required=True)
    command.add_argument("--repository", help="the new one, or the one that already exists")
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

    command = commands.add_parser("status", help="show a run, or list all of them")
    command.add_argument("run", nargs="?")
    command.set_defaults(command=status)

    command = commands.add_parser("agents", help="show which agent does each kind of task")
    command.set_defaults(command=agents)

    command = commands.add_parser(
        "benchmark", help="try Nagare on small projects, with real agents (uses the subscription)"
    )
    command.add_argument("projects", nargs="*", metavar="project", help="all of them, if left out")
    command.add_argument("--times", type=_positive, default=1, help="how often to run each one")
    command.add_argument("--jobs", type=_positive, default=3, help="how many at the same time")
    command.set_defaults(command=benchmark)
    return parser


if __name__ == "__main__":
    sys.exit(main())
