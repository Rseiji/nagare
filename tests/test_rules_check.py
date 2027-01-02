"""What the check of the rules measures, in temporary folders."""

import subprocess
import sys

import measure
import pytest

LONG = "Always run the whole test suite before you say that it is done."


@pytest.fixture
def user(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    return tmp_path / "home" / ".claude"


@pytest.fixture
def root(tmp_path):
    return tmp_path / "work" / "project"


def write(folder, **files):
    for name, text in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def names(items):
    return [item.name for item in items]


def test_what_loads_always_is_apart_from_what_loads_later(root, user):
    write(
        root,
        **{
            "CLAUDE.md": "one\ntwo\n",
            "CLAUDE.local.md": "mine",
            "AGENTS.md": "not read, because there is a CLAUDE.md",
            ".claude/rules/all.md": "always",
            ".claude/rules/deep/api.md": '---\npaths:\n  - "src/**"\n---\nonly there',
            "src/CLAUDE.md": "nested",
            "src/.claude/rules/x.md": "nested rule",
            "node_modules/lib/CLAUDE.md": "of a library",
        },
    )
    write(root.parent, **{"CLAUDE.md": "above"})
    write(user, **{"CLAUDE.md": "everywhere", "rules/mine.md": "also everywhere"})
    report = measure.measure(root, user)
    assert sorted(names(report.always)) == sorted(
        [
            "CLAUDE.md",
            "CLAUDE.local.md",
            ".claude/rules/all.md",
            str(root.parent / "CLAUDE.md"),
            "~/.claude/CLAUDE.md",
            "~/.claude/rules/mine.md",
        ]
    )
    assert sorted(names(report.later)) == [
        ".claude/rules/deep/api.md",
        "src/.claude/rules/x.md",
        "src/CLAUDE.md",
    ]
    assert report.always[0].lines == 2


def test_agents_md_is_read_only_when_it_is_alone(root, user):
    write(root, **{"AGENTS.md": "for any agent"})
    assert names(measure.measure(root, user).always) == ["AGENTS.md"]


def test_an_import_is_loaded_together(root, user):
    write(
        root,
        **{
            "CLAUDE.md": "See @docs/a.md, and me@example.com and @someone.\n"
            "`@docs/no.md`\n```\n@docs/no.md\n```\n@docs/gone.md",
            "docs/a.md": "@b.md",
            "docs/b.md": "@a.md",
            "docs/no.md": "only mentioned",
        },
    )
    report = measure.measure(root, user)
    assert names(report.always) == ["CLAUDE.md", "docs/a.md", "docs/b.md"]
    assert report.warnings == ["CLAUDE.md imports docs/gone.md, which does not exist"]


def test_only_the_description_of_a_skill_loads_always(root, user):
    write(
        root,
        **{
            ".claude/skills/one/SKILL.md": "---\nname: one\ndescription: >\n  Does\n  one.\n---\nx",
            ".claude/skills/two/SKILL.md": "---\ndescription: Two.\n"
            "disable-model-invocation: true\n---\n" + "x\n" * 600,
            ".claude/agents/three.md": "---\nname: three\ndescription: Three.\n---\nA long prompt",
        },
    )
    report = measure.measure(root, user)
    assert report.always == []
    assert [item.text for item in report.listed] == ["Does one.", "Three."]
    assert report.warnings == [".claude/skills/two/SKILL.md has more than 500 lines"]


def test_facts_to_look_at(root, user):
    write(
        root,
        **{
            "CLAUDE.md": f"- {LONG}\n`src/old.py`, `src/new.py`, `new.py`, `gone/`, `feat/x`\n"
            + "x\n" * 200,
            ".claude/rules/tests.md": f"* {LONG}",
            "src/new.py": "",
        },
    )
    warnings = measure.measure(root, user).warnings
    assert "CLAUDE.md has more than 200 lines" in warnings
    assert "CLAUDE.md mentions, and was not found: gone/, src/old.py" in warnings
    assert any("CLAUDE.md and .claude/rules/tests.md" in text for text in warnings)
    assert len(warnings) == 3


def test_comments_do_not_count_and_memory_is_cut(root, user):
    write(root, **{"CLAUDE.md": "<!-- for\npeople -->\nrule\n"})
    folder = "".join(letter if letter.isalnum() else "-" for letter in str(root))
    write(user, **{f"projects/{folder}/memory/MEMORY.md": "line\n" * 300})
    rule, memory = measure.measure(root, user).always
    assert rule.text == "rule\n"
    assert memory.lines == 200


def test_the_command_changes_nothing_and_hides_values(root, user):
    write(
        root,
        **{
            "CLAUDE.md": "rule",
            ".mcp.json": '{"mcpServers": {"board": {"env": {"KEY": "secret-value"}}}}',
            ".claude/settings.json": '{"hooks": {"Stop": [{"hooks": []}]}}',
            ".claude/settings.local.json": "{ not json",
        },
    )
    before = {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}
    line = [sys.executable, "-B", measure.__file__, str(root)]
    done = subprocess.run(line, capture_output=True, text=True, check=True)
    assert "connections board" in done.stdout
    assert "1 groups of hooks (Stop)" in done.stdout
    assert "secret-value" not in done.stdout
    assert {path: path.read_bytes() for path in root.rglob("*") if path.is_file()} == before


def test_a_missing_folder_is_reported(tmp_path):
    line = [sys.executable, "-B", measure.__file__, str(tmp_path / "no")]
    done = subprocess.run(line, capture_output=True, text=True, check=False)
    assert (done.returncode, "is not a folder" in done.stderr) == (1, True)
