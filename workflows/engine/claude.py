"""Opens Claude Code without a screen, locked inside a copy of the project.

Three barriers work together, because none covers everything:
- permission rules limit the file tools (Read, Edit, Write);
- the sandbox limits the terminal command, including what a test does;
- a short list of environment variables keeps tokens and keys out.
"""

import contextlib
import json
import os
import shutil
import signal
import subprocess
from pathlib import Path
from typing import Any

from workflows.engine.agent import (
    AgentError,
    AgentPaused,
    AgentReply,
    AgentRequest,
    BudgetReached,
    Usage,
)

# A permission rule covers one plain command: with any of these, it would be denied.
SHELL_CHARACTERS = set("&|;<>()$`\n*\\")

READ_TOOLS = ["Read", "Glob", "Grep"]
EDIT_TOOLS = ["Edit", "Write"]

# A change here could run a command outside the sandbox later.
PROTECTED = [".git", ".claude", ".mcp.json", ".venv"]

# Everything else is left out: an API key here would also be billed apart.
ENVIRONMENT = ["HOME", "PATH", "USER", "LANG", "LC_ALL", "TZ", "TMPDIR", "CLAUDE_CONFIG_DIR"]

INSTRUCTIONS = """\
You work inside one step of a workflow. Nobody can answer questions during it.
Work only in the current folder. Anything outside it is blocked, and so is the network.
Do not use git: a script commits your work. If CLAUDE.md exists, read it first.

Reply with one status:
- done: the task is complete.
- stuck: you cannot complete it. Say what is missing.
- off_script: completing it requires changing an acceptance criterion, changing the chosen
  design or adding a new part. Say which one, and do not make that change.
"""


class ClaudeAgent:
    def __init__(self, program: str = "claude"):
        # A command started from outside a terminal may not have this folder in its path.
        home = str(Path.home() / ".local" / "bin" / program)
        self._program = shutil.which(program) or shutil.which(home) or program

    def run(self, request: AgentRequest) -> AgentReply:
        if request.workspace is None or not request.workspace.is_dir():
            raise AgentError("The agent needs a copy of the project to work in.")
        if SHELL_CHARACTERS & set(request.check_command or ""):
            raise AgentError("The check command must be a single plain command.")
        code, output, errors = _execute(command(self._program, request), message(request), request)
        return read_reply(request, code, output, errors)


def message(request: AgentRequest) -> str:
    text = request.prompt
    if request.check_command:
        text += f"\n\nTo check your work, run exactly `{request.check_command}`, alone."
    if request.feedback:
        text += f"\n\nYour last result was not accepted. What has to change:\n{request.feedback}"
    return text


def command(program: str, request: AgentRequest) -> list[str]:
    tools = [*READ_TOOLS]
    if request.can_edit:
        tools += EDIT_TOOLS
    if request.check_command:
        tools.append("Bash")
    arguments = [
        # The agent dies with the script, so a resumed run never has two at work.
        *("setpriv", "--pdeathsig", "KILL", "--"),
        *(program, "--print", "--verbose", "--output-format", "stream-json"),
        *("--model", request.model),
        *("--append-system-prompt", INSTRUCTIONS),
        *("--json-schema", json.dumps(_reply_schema(request))),
        *("--tools", ",".join(tools)),
        *("--permission-mode", "dontAsk"),
        *("--settings", json.dumps(_settings(request))),
        # Nothing from the user's machine: no hooks, skills, connections or saved session.
        *("--setting-sources", ""),
        "--strict-mcp-config",
        "--disable-slash-commands",
        "--no-session-persistence",
    ]
    if request.budget_usd is not None:
        arguments += ["--max-budget-usd", f"{request.budget_usd:.4f}"]
    return arguments


def _settings(request: AgentRequest) -> dict[str, Any]:
    workspace = str(request.workspace.resolve())
    allow = ["Read(./**)"]
    if request.can_edit:
        allow.append("Edit(./**)")
    if request.check_command:
        allow.append(f"Bash({request.check_command})")
    return {
        "permissions": {
            "allow": allow,
            "deny": [f"Edit(./{name})" for name in PROTECTED]
            + [f"Edit(./{name}/**)" for name in PROTECTED],
        },
        "sandbox": {
            "enabled": True,
            "failIfUnavailable": True,
            "allowUnsandboxedCommands": False,
            "autoAllowBashIfSandboxed": False,
            "filesystem": {
                # /mnt holds the Windows disks on WSL.
                "denyRead": ["~/", "/mnt"],
                "allowRead": [workspace],
                "denyWrite": [f"{workspace}/{name}" for name in PROTECTED],
            },
        },
    }


def _reply_schema(request: AgentRequest) -> dict[str, Any]:
    properties: dict[str, Any] = {
        "status": {"enum": ["done", "stuck", "off_script"]},
        "summary": {"type": "string"},
    }
    if request.data_schema:
        properties["data"] = request.data_schema
    # `data` is not required: a stuck agent may have nothing to give.
    return {"type": "object", "properties": properties, "required": ["status", "summary"]}


def _execute(arguments: list[str], text: str, request: AgentRequest) -> tuple[int, str, str]:
    environment = {name: os.environ[name] for name in ENVIRONMENT if name in os.environ}
    environment["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] = "1"
    try:
        process = subprocess.Popen(
            arguments,
            cwd=request.workspace,
            env=environment,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            start_new_session=True,
        )
    except FileNotFoundError as error:
        raise AgentError(f"'{error.filename}' was not found on this machine.") from error
    try:
        output, errors = process.communicate(text, timeout=request.timeout_seconds)
    except subprocess.TimeoutExpired as error:
        minutes = request.timeout_seconds / 60
        raise AgentError(f"The agent passed the limit of {minutes:g} minutes.") from error
    finally:
        _kill_group(process)
    return process.returncode, output, errors


def _kill_group(process: subprocess.Popen) -> None:
    """End the agent and whatever it left running."""
    with contextlib.suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGKILL)
    process.wait()


def read_reply(request: AgentRequest, code: int, output: str, errors: str) -> AgentReply:
    events = _events(output)
    result = next((event for event in events if event.get("type") == "result"), None)
    usage = _usage(result)
    limit = _usage_limit(events)
    if limit and (result is None or result.get("is_error")):
        raise AgentPaused(limit, usage)
    if result is None:
        detail = errors.strip()[-500:] or "no output"
        raise AgentError(f"Claude Code ended with code {code} and no result: {detail}")
    if result.get("subtype") == "error_max_budget_usd":
        raise BudgetReached("The agent stopped at the spending limit.", usage)
    _check_isolation(request, events, usage)

    reply = result.get("structured_output")
    if result.get("is_error") or not isinstance(reply, dict):
        detail = str(result.get("result") or result.get("subtype"))[:500]
        raise AgentError(f"The agent gave no usable reply: {detail}", usage)
    if reply.get("status") not in ("done", "stuck", "off_script"):
        raise AgentError(f"The agent gave an unknown status: {reply.get('status')}", usage)
    if reply["status"] == "done" and request.data_schema and "data" not in reply:
        raise AgentError("The agent said it was done but left out the data.", usage)
    return AgentReply(
        reply["status"],
        str(reply.get("summary", "")),
        reply.get("data") or {},
        usage,
        [_describe(denial) for denial in result.get("permission_denials") or []],
    )


def _events(output: str) -> list[dict[str, Any]]:
    events = []
    for line in output.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            events.append(event)
    return events


def _usage(result: dict[str, Any] | None) -> Usage:
    if result is None:
        return Usage()
    counts = result.get("usage") or {}
    return Usage(
        input_tokens=counts.get("input_tokens", 0) + counts.get("cache_creation_input_tokens", 0),
        cached_tokens=counts.get("cache_read_input_tokens", 0),
        output_tokens=counts.get("output_tokens", 0),
        cost_usd=result.get("total_cost_usd") or 0.0,
    )


def _usage_limit(events: list[dict[str, Any]]) -> str | None:
    """Tell whether the subscription refused the call."""
    for event in reversed(events):
        info = event.get("rate_limit_info")
        if isinstance(info, dict):
            if info.get("status") != "rejected":
                return None
            return "The subscription has no usage left for now. Try again later."
    return None


def _check_isolation(request: AgentRequest, events: list[dict[str, Any]], usage: Usage) -> None:
    """Refuse the work if an update of Claude Code made an option stop working."""
    start = next((event for event in events if event.get("subtype") == "init"), {})
    allowed = {*READ_TOOLS, *EDIT_TOOLS, "Bash", "StructuredOutput"}
    extra = set(start.get("tools", ["unknown"])) - allowed
    if extra or start.get("mcp_servers"):
        raise AgentError("The agent had more tools or connections than it should.", usage)
    if Path(start.get("cwd", "")) != request.workspace.resolve():
        raise AgentError("The agent did not work in the copy of the project.", usage)


def _describe(denial: dict[str, Any]) -> str:
    details = denial.get("tool_input") or {}
    target = details.get("command") or details.get("file_path") or details.get("path") or ""
    return f"{denial.get('tool_name')} {target}".strip()
