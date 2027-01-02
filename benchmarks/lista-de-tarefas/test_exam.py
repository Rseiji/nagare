from functools import partial

import pytest
from program import run


@pytest.fixture
def tasks(tmp_path):
    return partial(run, tmp_path, "tarefas.py")


def test_add_gives_numbers_in_order(tasks):
    assert tasks("adicionar", "Comprar pão") == (0, "Adicionada: 1. Comprar pão", "")
    assert tasks("adicionar", "Ligar") == (0, "Adicionada: 2. Ligar", "")


def test_list_shows_what_is_done(tasks):
    tasks("adicionar", "Comprar pão")
    tasks("adicionar", "Ligar")
    tasks("concluir", "2")
    assert tasks("listar") == (0, "1. [ ] Comprar pão\n2. [x] Ligar", "")


def test_empty_list(tasks):
    assert tasks("listar") == (0, "Nenhuma tarefa.", "")


def test_finish_twice(tasks):
    tasks("adicionar", "Comprar pão")
    for _ in range(2):
        assert tasks("concluir", "1") == (0, "Concluída: 1. Comprar pão", "")
    assert tasks("listar")[1] == "1. [x] Comprar pão"


def test_remove_keeps_the_other_numbers(tasks):
    for text in ("a", "b", "c"):
        tasks("adicionar", text)
    assert tasks("remover", "2") == (0, "Removida: 2. b", "")
    assert tasks("listar")[1] == "1. [ ] a\n3. [ ] c"


def test_a_removed_number_is_never_used_again(tasks):
    tasks("adicionar", "a")
    tasks("adicionar", "b")
    tasks("remover", "2")
    assert tasks("adicionar", "c")[1] == "Adicionada: 3. c"


def test_a_number_is_not_used_again_after_the_list_is_empty(tasks):
    tasks("adicionar", "a")
    tasks("remover", "1")
    assert tasks("listar")[1] == "Nenhuma tarefa."
    assert tasks("adicionar", "b")[1] == "Adicionada: 2. b"


@pytest.mark.parametrize("action", ["concluir", "remover"])
def test_a_number_that_does_not_exist(tasks, action):
    tasks("adicionar", "a")
    assert tasks(action, "9") == (1, "", "erro: tarefa 9 não existe")
    assert tasks("listar")[1] == "1. [ ] a"


@pytest.mark.parametrize("text", ["", "   "])
def test_empty_text(tasks, text):
    assert tasks("adicionar", text) == (1, "", "erro: o texto está vazio")
    assert tasks("listar")[1] == "Nenhuma tarefa."


@pytest.mark.parametrize(
    "arguments", [("listar",), ("adicionar", "a"), ("concluir", "1"), ("remover", "1")]
)
def test_a_broken_file_is_not_touched(tasks, tmp_path, arguments):
    file = tmp_path / "tarefas.json"
    file.write_text("{ broken", encoding="utf-8")
    assert tasks(*arguments) == (1, "", "erro: tarefas.json está estragado")
    assert file.read_text(encoding="utf-8") == "{ broken"
