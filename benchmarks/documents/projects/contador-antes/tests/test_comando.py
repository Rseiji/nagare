import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
EXAMPLE = "O gato viu o rato. O rato fugiu!"


def run(*arguments: str) -> tuple[int, str, str]:
    result = subprocess.run(
        [sys.executable, "-m", "contador", *arguments],
        cwd=ROOT,
        capture_output=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        check=False,
    )
    return result.returncode, result.stdout, result.stderr


def write(folder: Path, text: str) -> str:
    path = folder / "texto.txt"
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_shows_only_the_total(tmp_path: Path) -> None:
    assert run(write(tmp_path, EXAMPLE)) == (0, "Total: 8\n", "")


def test_empty_file(tmp_path: Path) -> None:
    assert run(write(tmp_path, "")) == (0, "Total: 0\n", "")


def test_missing_file(tmp_path: Path) -> None:
    path = str(tmp_path / "nada.txt")
    assert run(path) == (1, "", f"Arquivo não encontrado: {path}\n")


def test_top_words(tmp_path: Path) -> None:
    assert run(write(tmp_path, EXAMPLE), "--top", "2") == (0, "Total: 8\no: 3\nrato: 2\n", "")


def test_tie_is_alphabetical(tmp_path: Path) -> None:
    path = write(tmp_path, "uva pera uva pera")
    assert run(path, "--top", "2") == (0, "Total: 4\npera: 2\nuva: 2\n", "")


@pytest.mark.parametrize("value", ["0", "-1", "dois", "1.5"])
def test_invalid_top_is_rejected_before_reading_the_file(tmp_path: Path, value: str) -> None:
    code, output, error = run(str(tmp_path / "nada.txt"), "--top", value)
    assert (code, output) == (2, "")
    assert "deve ser um número inteiro maior que 0" in error
    assert "Arquivo não encontrado" not in error
