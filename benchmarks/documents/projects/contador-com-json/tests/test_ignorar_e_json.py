import json
import os
import subprocess
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import pytest

from contador.palavras import contar

ROOT = Path(__file__).parent.parent
EXAMPLE = "O gato viu o rato. O rato fugiu!"


def run(*arguments: str, cwd: Path = ROOT) -> tuple[int, str, str]:
    result = subprocess.run(
        [sys.executable, "-m", "contador", *arguments],
        cwd=cwd,
        capture_output=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONPATH": str(ROOT)},
        check=False,
    )
    return result.returncode, result.stdout, result.stderr


def write(folder: Path, name: str, text: str) -> str:
    path = folder / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_ignored_words_follow_the_same_rule_as_the_text() -> None:
    decomposed = unicodedata.normalize("NFD", "AÇÃO")
    counts = contar("Ação, rato_gato. Fim", ignoradas=f"{decomposed}\nRATO!")
    assert counts == Counter({"gato": 1, "fim": 1})


def test_ignoring_a_word_does_not_ignore_parts_of_other_words() -> None:
    assert contar("o ovo", ignoradas="o") == Counter({"ovo": 1})


@pytest.mark.parametrize(
    ("ignored", "options", "expected"),
    [
        ("o", ["--top", "2"], "Total: 5\nrato: 2\nfugiu: 1\n"),
        ("RATO, viu\nGato\n", [], "Total: 4\n"),
        ("", [], "Total: 8\n"),
    ],
)
def test_ignore_option(tmp_path: Path, ignored: str, options: list[str], expected: str) -> None:
    text = write(tmp_path, "texto.txt", EXAMPLE)
    words = write(tmp_path, "ignoradas.txt", ignored)
    assert run(text, "--ignorar", words, *options) == (0, expected, "")


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ([], {"total": 8}),
        (
            ["--top", "2"],
            {
                "total": 8,
                "palavras": [
                    {"palavra": "o", "quantidade": 3},
                    {"palavra": "rato", "quantidade": 2},
                ],
            },
        ),
    ],
)
def test_json_option(tmp_path: Path, options: list[str], expected: dict[str, object]) -> None:
    code, output, error = run(write(tmp_path, "texto.txt", EXAMPLE), "--json", *options)
    assert (code, error) == (0, "")
    assert json.loads(output) == expected


def test_both_options(tmp_path: Path) -> None:
    text = write(tmp_path, "texto.txt", EXAMPLE)
    words = write(tmp_path, "ignoradas.txt", "o")
    expected = '{"total": 5, "palavras": [{"palavra": "rato", "quantidade": 2}]}\n'
    assert run(text, "--ignorar", words, "--json", "--top", "1") == (0, expected, "")


def test_json_list_is_empty_when_no_word_is_left(tmp_path: Path) -> None:
    text = write(tmp_path, "texto.txt", "o O")
    words = write(tmp_path, "ignoradas.txt", "o")
    expected = '{"total": 0, "palavras": []}\n'
    assert run(text, "--ignorar", words, "--json", "--top", "3") == (0, expected, "")


def test_json_keeps_accents(tmp_path: Path) -> None:
    _, output, _ = run(write(tmp_path, "texto.txt", "Ação"), "--json", "--top", "1")
    assert '"ação"' in output


@pytest.mark.parametrize("options", [[], ["--json"]])
def test_missing_ignore_file_shows_the_path_as_typed(tmp_path: Path, options: list[str]) -> None:
    write(tmp_path, "texto.txt", EXAMPLE)
    result = run("texto.txt", "--ignorar", "./nada.txt", *options, cwd=tmp_path)
    assert result == (1, "", "Arquivo não encontrado: ./nada.txt\n")


def test_missing_text_is_reported_before_missing_ignore_file(tmp_path: Path) -> None:
    result = run("texto.txt", "--ignorar", "ignoradas.txt", cwd=tmp_path)
    assert result == (1, "", "Arquivo não encontrado: texto.txt\n")
