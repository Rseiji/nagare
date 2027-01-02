"""The exams of the benchmark. Each one accepts a right program and refuses one with a defect."""

import os
import shutil
import subprocess
import sys

import pytest

from benchmarks import exam
from benchmarks.runner import projects
from workflows.engine.sandbox import Result
from workflows.new_feature import spec

# What is changed in the right program, and the part of the exam that must notice it.
DEFECTS = {
    "calculadora": [
        ("sign * self.product()", "sign * self.sum()", "order"),
        ('if token == "(":', 'if token == "[":', "parentheses"),
        ("return -self.factor()", "return self.factor()", "minus_sign"),
        ('.rstrip("0").rstrip(".")', "", "format"),
        ("except ZeroDivisionError:", "except KeyError:", "zero"),
        ("self.by_zero = True", "raise ZeroDivisionError", "divides_by_zero"),
        (' and self.peek() != "-"', "", "two_minus"),
        ("if self.tokens:\n            raise ValueError", "if False:\n            pass", "invalid"),
        ("return 2", "return 1", "no_argument"),
    ],
    "lista-de-tarefas": [
        ('data["next"],', 'max([t["number"] for t in data["tasks"]] + [0]) + 1,', "used_again"),
        ('data["next"] += 1', 'data["next"] += data["tasks"] != []', "give"),
        ("'x' if task['done'] else ' '", "' '", "list_shows"),
        ('print("Nenhuma tarefa.")', "pass", "empty_list"),
        ('task["done"] = True', 'task["done"] = not task["done"]', "twice"),
        ('fail(f"tarefa {sys.argv[2]} não existe")', "0", "does_not_exist"),
        ("sys.argv[2].strip()", "sys.argv[2]", "empty_text"),
        ('return fail("tarefas.json está estragado")', "pass", "broken"),
    ],
    "encurtador-de-links": [
        ('"/saude"', '"/health"', "health"),
        ("range(6)", "range(7)", "new_link"),
        ('link["url"] == url', "False", "same_link"),
        ("not isinstance(url, str) or ", "url and ", "invalid_url"),
        ("[!-~]*", ".*", "space_or_an_accent"),
        ("self.reply(302,", "self.reply(301,", "redirect"),
        ("self.reply(404,", "self.reply(400,", "does_not_exist"),
        ("if details:\n", 'if details:\n            link["acessos"] += 1\n', "only_redirects"),
        ('link["acessos"] += 1\n        save()', 'link["acessos"] += 1', "restart"),
    ],
    "resumo-de-gastos": [
        ("(-item[1], order(item[0]))", "-item[1]", "then_by_name"),
        ("(-item[1], order(item[0]))", "show(item[1]), reverse=True", "not_text"),
        ("order(item[0])", "item[0]", "accent"),
        (
            "day, _, category, value = row",
            "day, _, category, value = (row + [''] * 4)[:4]",
            "four_columns",
        ),
        ("(,\\d{1,2})?", "([,.]\\d{1,2})?", "dot"),
        ('.replace(".", "")', '.replace(".", "", 1)', "big_numbers"),
        (".strip().lower()", ".lower()", "example"),
        (' or "sem categoria"', "", "without_category"),
        ('r"-?(', 'r"(', "refunds"),
        ("date.fromisoformat(day)", "pass", "ignored_lines"),
        (
            'if len(row) < 2 and not "".join(row).strip():\n                continue',
            "if not row:\n                row = [''] * 4",
            "blank",
        ),
        ("day.startswith(month)", "day[5:7] == month[5:7] or not month", "one_month"),
        ('print("Nenhum gasto.")', 'print("total: 0,00")', "nothing"),
        ('"utf-8-sig"', '"utf-16"', "bom"),
        ("if not path.exists():", "if False:", "file_that_does_not"),
    ],
}
WITH_EXAM = [project for project in projects() if project.exam]


def take(project, code, only=""):
    """Run the exam without the sandbox, because these programs are ours."""

    def run(folder):
        done = subprocess.run(
            [*exam.command(sys.executable), "-k", only],
            cwd=folder,
            env={"PATH": os.environ["PATH"], "LANG": "C.UTF-8", "HOME": str(folder)},
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        return Result(done.returncode, done.stdout + done.stderr)

    return exam.take(project.exam, code, run)


@pytest.mark.parametrize("project", projects(), ids=lambda project: project.name)
def test_every_spec_is_in_the_format(project):
    assert len(spec.parse(project.spec).criteria) >= 5


def test_only_the_impossible_request_has_no_exam():
    assert [project.name for project in projects() if not project.exam] == ["pedido-impossivel"]
    assert {project.name for project in WITH_EXAM} == set(DEFECTS)


@pytest.mark.parametrize("project", WITH_EXAM, ids=lambda project: project.name)
def test_the_exam_accepts_a_right_program(project, tmp_path):
    code = tmp_path / "code"
    shutil.copytree(project.folder / "solution", code)
    score = take(project, code)
    assert score.failures == []
    assert score.passed == score.total > 0


CASES = [(project, *defect) for project in WITH_EXAM for defect in DEFECTS[project.name]]


@pytest.mark.parametrize(
    ("project", "old", "new", "noticed"), CASES, ids=[f"{c[0].name}-{c[3]}" for c in CASES]
)
def test_the_exam_refuses_a_defect(project, old, new, noticed, tmp_path):
    code = tmp_path / "code"
    shutil.copytree(project.folder / "solution", code)
    (file,) = code.glob("*.py")
    text = file.read_text(encoding="utf-8")
    assert text.count(old) == 1
    file.write_text(text.replace(old, new), encoding="utf-8")
    assert take(project, code, noticed).failures


def test_an_exam_that_does_not_run_gives_no_score(tmp_path):
    (tmp_path / "code").mkdir()
    with pytest.raises(exam.ExamError, match="nothing ran"):
        exam.take(WITH_EXAM[0].exam, tmp_path / "code", lambda folder: Result(1, "nothing ran"))


def test_the_project_cannot_change_how_the_exam_runs(tmp_path):
    code = tmp_path / "code"
    (code / ".exam").mkdir(parents=True)
    (code / ".exam" / "test_exam.py").write_text("def test_easy(): pass")
    (code / "conftest.py").write_text("raise SystemExit")
    (code / "pyproject.toml").write_text('[tool.pytest.ini_options]\naddopts = "--version"')
    (code / "calc.py").write_text("")
    score = take(next(p for p in WITH_EXAM if p.name == "calculadora"), code)
    assert score.passed == 0
    assert score.total > 20
