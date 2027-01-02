"""Testes de aceite: rodam o comando como um usuário faria."""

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


@pytest.mark.parametrize(
    ("text", "total"),
    [
        (EXAMPLE, 8),
        ("Água, café e pão:\n2 xícaras; 10 fatias.\n", 8),
        ("um dois três", 3),
    ],
)
def test_criterion_1_total(tmp_path: Path, text: str, total: int) -> None:
    result = run(tmp_path, write(tmp_path, text))
    assert result.stdout == f"Total: {total}\n"
    assert result.returncode == 0


@pytest.mark.parametrize("name", ["texto.txt", "vazio.txt"])
def test_criterion_2_empty_file(tmp_path: Path, name: str) -> None:
    result = run(tmp_path, write(tmp_path, "", name))
    assert result.stdout == "Total: 0\n"
    assert result.returncode == 0


@pytest.mark.parametrize("path", ["nao_existe.txt", "./pasta/outro arquivo.txt"])
def test_criterion_3_missing_file(tmp_path: Path, path: str) -> None:
    result = run(tmp_path, path)
    assert result.stderr == f"Arquivo não encontrado: {path}\n"
    assert result.stdout == ""
    assert result.returncode == 1


def test_criterion_3_missing_file_absolute_path(tmp_path: Path) -> None:
    path = str(tmp_path / "sumiu.txt")
    result = run(tmp_path, path, "--top", "2")
    assert result.stderr == f"Arquivo não encontrado: {path}\n"
    assert result.stdout == ""
    assert result.returncode == 1


def test_criterion_4_top_two(tmp_path: Path) -> None:
    result = run(tmp_path, write(tmp_path, EXAMPLE), "--top", "2")
    assert result.stdout == "Total: 8\no: 3\nrato: 2\n"
    assert result.returncode == 0


def test_criterion_4_top_another_text(tmp_path: Path) -> None:
    text = "Sol, lua, SOL! mar... Mar? sol; mar sol céu céu céu céu céu"
    result = run(tmp_path, write(tmp_path, text), "--top", "3")
    assert result.stdout == "Total: 13\ncéu: 5\nsol: 4\nmar: 3\n"
    assert result.returncode == 0


def test_criterion_5_tie_alphabetical(tmp_path: Path) -> None:
    result = run(tmp_path, write(tmp_path, "uva pera uva pera"), "--top", "2")
    assert result.stdout == "Total: 4\npera: 2\nuva: 2\n"
    assert result.returncode == 0


def test_criterion_5_tie_with_accent(tmp_path: Path) -> None:
    text = "uva kiwi água uva kiwi água"
    result = run(tmp_path, write(tmp_path, text), "--top", "3")
    assert result.stdout == "Total: 6\nágua: 2\nkiwi: 2\nuva: 2\n"
    assert result.returncode == 0


@pytest.mark.parametrize("text", [EXAMPLE, ""])
def test_criterion_6_top_zero(tmp_path: Path, text: str) -> None:
    result = run(tmp_path, write(tmp_path, text), "--top", "0")
    assert result.stderr.strip() != ""
    assert result.stdout == ""
    assert result.returncode == 2
