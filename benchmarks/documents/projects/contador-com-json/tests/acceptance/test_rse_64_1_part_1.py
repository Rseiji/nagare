# fmt: off
# ruff: noqa
# mypy: ignore-errors
"""Testes de aceite de --ignorar e --json: rodam o comando como um usuário faria."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path.cwd().resolve()
EXAMPLE = "O gato viu o rato. O rato fugiu!"


def run(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT)
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, "-m", "contador", *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        encoding="utf-8",
        timeout=30,
    )


def write(tmp_path: Path, text: str, name: str = "texto.txt") -> str:
    (tmp_path / name).write_text(text, encoding="utf-8")
    return name


def ignored(tmp_path: Path, text: str) -> str:
    return write(tmp_path, text, "ignoradas.txt")


def test_criterion_1_ignored_word_with_top(tmp_path: Path) -> None:
    text = write(tmp_path, EXAMPLE)
    result = run(tmp_path, text, "--ignorar", ignored(tmp_path, "o"), "--top", "2")
    assert result.stdout == "Total: 5\nrato: 2\nfugiu: 1\n"
    assert result.returncode == 0


def test_criterion_1_another_text_with_accents(tmp_path: Path) -> None:
    text = write(tmp_path, "Pão e café. E PÃO de mel, e água.")
    result = run(tmp_path, text, "--top", "2", "--ignorar", ignored(tmp_path, "E\nde\n"))
    assert result.stdout == "Total: 5\npão: 2\nágua: 1\n"
    assert result.returncode == 0


def test_criterion_2_case_punctuation_and_lines(tmp_path: Path) -> None:
    text = write(tmp_path, EXAMPLE)
    result = run(tmp_path, text, "--ignorar", ignored(tmp_path, "RATO, viu\nGato\n"))
    assert result.stdout == "Total: 4\n"


def test_criterion_2_another_list(tmp_path: Path) -> None:
    text = write(tmp_path, EXAMPLE)
    result = run(tmp_path, text, "--ignorar", ignored(tmp_path, "FUGIU!...o;ausente"))
    assert result.stdout == "Total: 4\n"


@pytest.mark.parametrize(("content", "total"), [(EXAMPLE, 8), ("um dois três", 3)])
def test_criterion_3_empty_ignore_file(tmp_path: Path, content: str, total: int) -> None:
    text = write(tmp_path, content)
    result = run(tmp_path, text, "--ignorar", ignored(tmp_path, ""))
    assert result.stdout == f"Total: {total}\n"


@pytest.mark.parametrize("path", ["nao_existe.txt", "./pasta/outra lista.txt"])
def test_criterion_4_missing_ignore_file(tmp_path: Path, path: str) -> None:
    result = run(tmp_path, write(tmp_path, EXAMPLE), "--ignorar", path)
    assert result.stderr == f"Arquivo não encontrado: {path}\n"
    assert result.stdout == ""
    assert result.returncode == 1


def test_criterion_4_missing_ignore_file_with_top_and_json(tmp_path: Path) -> None:
    path = str(tmp_path / "sumiu.txt")
    text = write(tmp_path, EXAMPLE)
    result = run(tmp_path, text, "--ignorar", path, "--top", "2", "--json")
    assert result.stderr == f"Arquivo não encontrado: {path}\n"
    assert result.stdout == ""
    assert result.returncode == 1


def test_criterion_5_json_with_top(tmp_path: Path) -> None:
    result = run(tmp_path, write(tmp_path, EXAMPLE), "--json", "--top", "2")
    assert json.loads(result.stdout) == {
        "total": 8,
        "palavras": [
            {"palavra": "o", "quantidade": 3},
            {"palavra": "rato", "quantidade": 2},
        ],
    }
    assert result.returncode == 0


def test_criterion_5_another_text(tmp_path: Path) -> None:
    text = write(tmp_path, "sol lua SOL mar mar sol")
    result = run(tmp_path, text, "--top", "2", "--json")
    assert json.loads(result.stdout) == {
        "total": 6,
        "palavras": [
            {"palavra": "sol", "quantidade": 3},
            {"palavra": "mar", "quantidade": 2},
        ],
    }
    assert result.returncode == 0


@pytest.mark.parametrize(("content", "total"), [(EXAMPLE, 8), ("um dois três", 3), ("", 0)])
def test_criterion_6_json_without_top(tmp_path: Path, content: str, total: int) -> None:
    result = run(tmp_path, write(tmp_path, content), "--json")
    assert json.loads(result.stdout) == {"total": total}


@pytest.mark.parametrize(("content", "word"), [("Ação", "ação"), ("CORAÇÃO", "coração")])
def test_criterion_7_accents_not_escaped(tmp_path: Path, content: str, word: str) -> None:
    result = run(tmp_path, write(tmp_path, content), "--json", "--top", "1")
    assert f'"{word}"' in result.stdout
    assert "\\u" not in result.stdout
    assert json.loads(result.stdout)["palavras"] == [{"palavra": word, "quantidade": 1}]


def test_criterion_8_all_options(tmp_path: Path) -> None:
    text = write(tmp_path, EXAMPLE)
    result = run(tmp_path, text, "--json", "--ignorar", ignored(tmp_path, "o"), "--top", "1")
    assert json.loads(result.stdout) == {
        "total": 5,
        "palavras": [{"palavra": "rato", "quantidade": 2}],
    }


def test_criterion_8_another_list(tmp_path: Path) -> None:
    text = write(tmp_path, EXAMPLE)
    ignore_file = ignored(tmp_path, "O, Rato")
    result = run(tmp_path, text, "--top", "1", "--ignorar", ignore_file, "--json")
    assert json.loads(result.stdout) == {
        "total": 3,
        "palavras": [{"palavra": "fugiu", "quantidade": 1}],
    }
