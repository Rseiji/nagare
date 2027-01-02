"""Measures what Claude Code loads by itself in a repository. It only reads, and changes nothing.

Use: python3 measure.py [folder]

It shows sizes and facts, such as a file that is mentioned and does not exist. If a rule is
good or bad is not decided here.
"""

import argparse
import json
import os
import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

MAX_LINES = 200
"""What the documentation of Claude Code suggests for a CLAUDE.md."""
MAX_SKILL_LINES = 500
MEMORY_LINES = 200
MEMORY_BYTES = 25_000
IMPORT_DEPTH = 4
REPEATED = 40
"""Shorter lines, such as titles, are equal by chance."""
SHOWN = 15
SKIPPED = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".tox"}
NAMES = ("CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.local.md")

FENCE = re.compile(r"^[ \t]*(```|~~~).*?^[ \t]*\1[^\n]*$", re.MULTILINE | re.DOTALL)
COMMENT = re.compile(r"^[ \t]*<!--.*?-->[ \t]*\n?", re.MULTILINE | re.DOTALL)
SPAN = re.compile(r"`([^`\n]+)`")
IMPORT = re.compile(r"(?<![\w`@/.])@((?:\\ |[^\s`])+)")
MENTION = re.compile(r"(?:[\w.-]+/)+(?:[\w.-]+\.\w+)?")


@dataclass(frozen=True)
class Item:
    name: str
    text: str

    @property
    def lines(self) -> int:
        return len(self.text.splitlines())

    @property
    def tokens(self) -> int:
        """A rough estimate. Only Claude Code knows the real number."""
        return round(len(self.text) / 4)


@dataclass
class Report:
    always: list[Item]
    """In every session, also when the task has nothing to do with it."""
    listed: list[Item]
    """Only the description of each skill and subagent."""
    later: list[Item]
    """Only when Claude gets to that part, or uses that skill."""
    others: list[str]
    warnings: list[str]


def measure(root: Path, user: Path) -> Report:
    report = Report([], [], [], [], [])
    found = [root / name for name in NAMES]
    for parent in root.parents:
        if parent != Path(parent.anchor):
            found += [parent / name for name in NAMES]
    # The folder of the user can be above the repository, and it is not a project.
    found = [path for path in found if path.is_file() and path.parent != user]
    if not found:
        agents = [folder / "AGENTS.md" for folder in (root, *root.parents)]
        found = [path for path in agents if path.is_file()]
    found.append(user / "CLAUDE.md")
    seen: set[Path] = set()
    for path in found:
        _add(path, root, report, seen)
    for folder in (root / ".claude", user):
        _add_rules(folder, root, report, seen)
        _add_skills(folder, root, report)
        _add_settings(folder, root, report)
    _add_servers(root, report)
    _add_memory(root, user, report)
    files = list(_files(root))
    for path in files:
        nested = path.name in ("CLAUDE.md", "CLAUDE.local.md") and path not in seen
        if nested or (path.suffix == ".md" and _is_nested_rule(path, root)):
            report.later.append(Item(_name(path, root), _read(path)))
    _warn(root, report, {path.relative_to(root).as_posix() for path in files})
    return report


def _add(path: Path, root: Path, report: Report, seen: set[Path], depth: int = 0) -> None:
    """Add a file and what it imports, because an import is loaded together."""
    path = path.resolve()
    if path in seen or not path.is_file():
        return
    seen.add(path)
    text = COMMENT.sub("", _read(path))
    report.always.append(Item(_name(path, root), text))
    for name in IMPORT.findall(SPAN.sub("", FENCE.sub("", text))):
        target = Path(name.replace("\\ ", " ").rstrip(".,;:)")).expanduser()
        target = path.parent / target
        if target.is_file():
            if depth < IMPORT_DEPTH:
                _add(target, root, report, seen, depth + 1)
        elif "/" in name and target.suffix:
            report.warnings.append(f"{_name(path, root)} imports {name}, which does not exist")


def _add_rules(folder: Path, root: Path, report: Report, seen: set[Path]) -> None:
    for path in sorted((folder / "rules").rglob("*.md")):
        if _field(_read(path), "paths"):
            report.later.append(Item(_name(path, root), _read(path)))
        else:
            _add(path, root, report, seen)


def _add_skills(folder: Path, root: Path, report: Report) -> None:
    for path in sorted((folder / "skills").glob("*/SKILL.md")):
        text = _read(path)
        name = _name(path, root)
        report.later.append(Item(name, text))
        if len(text.splitlines()) > MAX_SKILL_LINES:
            report.warnings.append(f"{name} has more than {MAX_SKILL_LINES} lines")
        if _field(text, "disable-model-invocation") != "true":
            report.listed.append(Item(name, _field(text, "description")))
    for path in sorted((folder / "agents").rglob("*.md")):
        report.listed.append(Item(_name(path, root), _field(_read(path), "description")))


def _add_settings(folder: Path, root: Path, report: Report) -> None:
    for name in ("settings.json", "settings.local.json"):
        hooks = _json(folder / name).get("hooks")
        if isinstance(hooks, dict) and hooks:
            count = sum(len(entries) for entries in hooks.values() if isinstance(entries, list))
            events = ", ".join(sorted(hooks))
            report.others.append(
                f"{_name(folder / name, root)}: {count} groups of hooks ({events})"
            )


def _add_servers(root: Path, report: Report) -> None:
    # Only the names, because the rest may have keys.
    servers = _json(root / ".mcp.json").get("mcpServers")
    if isinstance(servers, dict) and servers:
        report.others.append(f".mcp.json: connections {', '.join(sorted(servers))}")


def _add_memory(root: Path, user: Path, report: Report) -> None:
    folder = re.sub(r"[^A-Za-z0-9]", "-", str(root))
    path = user / "projects" / folder / "memory" / "MEMORY.md"
    if path.is_file():
        text = "".join(_read(path).splitlines(keepends=True)[:MEMORY_LINES])[:MEMORY_BYTES]
        report.always.append(Item("memory of this project (MEMORY.md)", text))


def _is_nested_rule(path: Path, root: Path) -> bool:
    parts = path.relative_to(root).parts
    return any(parts[i : i + 2] == (".claude", "rules") for i in range(1, len(parts)))


def _warn(root: Path, report: Report, files: set[str]) -> None:
    places: dict[str, list[str]] = {}
    for item in report.always:
        if item.lines > MAX_LINES:
            report.warnings.append(f"{item.name} has more than {MAX_LINES} lines")
        for line in {line.strip(" -*\t") for line in item.text.splitlines()}:
            if len(line) >= REPEATED:
                places.setdefault(line, []).append(item.name)
        missing = sorted({name for name in _mentions(item.text) if not _exists(name, root, files)})
        if missing:
            report.warnings.append(f"{item.name} mentions, and was not found: {', '.join(missing)}")
    for line, names in places.items():
        if len(names) > 1:
            report.warnings.append(f"The same line is in {' and '.join(names)}: {line[:80]}")


def _mentions(text: str) -> Iterator[str]:
    """Files and folders of the project, written between backticks."""
    for span in SPAN.findall(FENCE.sub("", text)):
        if MENTION.fullmatch(span):
            yield span


def _exists(name: str, root: Path, files: set[str]) -> bool:
    if (root / name).exists():
        return True
    return any(f"/{name}" in f"/{path}" for path in files)


def _files(root: Path) -> Iterator[Path]:
    for folder, folders, names in os.walk(root):
        folders[:] = sorted(name for name in folders if name not in SKIPPED)
        yield from (Path(folder) / name for name in sorted(names))


def _field(text: str, name: str) -> str:
    """A field of the block at the start of the file, also when it has more than one line."""
    block = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*(\n|$)", text, re.DOTALL)
    found = block and re.search(
        rf"^{re.escape(name)}:[ \t]*(.*(?:\n(?:[ \t]+.*|- .*))*)", block[1], re.MULTILINE
    )
    return " ".join(found[1].split()).lstrip(">|- ").strip("\"'") if found else ""


def _json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def _name(path: Path, root: Path) -> str:
    for base, start in ((root, ""), (Path.home(), "~/")):
        if path.is_relative_to(base):
            return start + path.relative_to(base).as_posix()
    return str(path)


def show(report: Report) -> str:
    parts = [
        _table("In every session", report.always),
        _table("In every session, only the description", report.listed),
        _table("Only when needed", report.later),
    ]
    for title, lines in (("Also there", report.others), ("To look at", report.warnings)):
        parts.append(f"{title}:\n" + "\n".join(f"  {line}" for line in lines or ["nothing"]))
    total = sum(item.tokens for item in (*report.always, *report.listed))
    parts.append(f"Before any request: about {total} tokens, by estimate.")
    return "\n\n".join(parts)


def _table(title: str, items: list[Item]) -> str:
    ordered = sorted(items, key=lambda item: -item.tokens)
    lines = [
        f"  {item.lines:>5} lines {item.tokens:>7} tokens  {item.name}" for item in ordered[:SHOWN]
    ]
    if len(ordered) > SHOWN:
        rest = sum(item.tokens for item in ordered[SHOWN:])
        lines.append(f"        and {len(ordered) - SHOWN} more, with {rest} tokens")
    total = sum(item.tokens for item in items)
    return "\n".join([f"{title}: {len(items)} files, {total} tokens", *lines])


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure what Claude Code loads by itself.")
    parser.add_argument("folder", type=Path, nargs="?", default=Path())
    root = parser.parse_args().folder.resolve()
    if not root.is_dir():
        print(f"Error: {root} is not a folder.", file=sys.stderr)
        return 1
    user = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").resolve()
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"{root}\n\n{show(measure(root, user))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
