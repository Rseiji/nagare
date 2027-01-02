import pytest
from program import run

HEADER = "data,descricao,categoria,valor\n"


@pytest.fixture
def total(tmp_path):
    def read(text, *arguments, encoding="utf-8"):
        (tmp_path / "g.csv").write_text(HEADER + text, encoding=encoding)
        code, out, _ = run(tmp_path, "gastos.py", "g.csv", *arguments)
        assert code == 0
        return out.splitlines()

    return read


def test_the_example(total):
    text = (
        '2026-03-01,Mercado,Alimentação,"1.100,50"\n'
        "2026-03-02,Ônibus,transporte,12\n"
        '2026-03-05,Padaria, alimentação ,"9,5"\n'
    )
    assert total(text) == ["alimentação: 1.110,00", "transporte: 12,00", "total: 1.122,00"]


def test_order_by_total_and_then_by_name(total):
    text = "2026-01-01,a,casa,10\n2026-01-01,b,lazer,9\n2026-01-01,c,bar,10\n"
    assert total(text) == ["bar: 10,00", "casa: 10,00", "lazer: 9,00", "total: 29,00"]


def test_an_accent_does_not_change_the_order(total):
    text = "2026-01-01,a,bar,10\n2026-01-01,b,água,10\n"
    assert total(text) == ["água: 10,00", "bar: 10,00", "total: 20,00"]


def test_the_order_uses_numbers_and_not_text(total):
    text = "2026-01-01,a,casa,9\n2026-01-01,b,lazer,1000\n"
    assert total(text) == ["lazer: 1.000,00", "casa: 9,00", "total: 1.009,00"]


def test_big_numbers(total):
    text = '2026-01-01,a,casa,"1.234.567,89"\n'
    assert total(text) == ["casa: 1.234.567,89", "total: 1.234.567,89"]


def test_cents_are_exact(total):
    text = '2026-01-01,a,casa,"0,10"\n' * 30
    assert total(text) == ["casa: 3,00", "total: 3,00"]


def test_without_category(total):
    text = "2026-01-01,a,,5\n2026-01-01,b,  ,6\n"
    assert total(text) == ["sem categoria: 11,00", "total: 11,00"]


def test_refunds(total):
    text = '2026-01-01,a,casa,"50,00"\n2026-01-02,b,casa,"-20,00"\n'
    assert total(text) == ["casa: 30,00", "total: 30,00"]


def test_ignored_lines(total):
    text = (
        "2026-01-01,a,casa,5\n2026-02-30,b,casa,5\n01/02/2026,c,casa,5\n"
        "2026-01-01,d,casa,abc\n2026-01-01,e,casa,\n\n"
    )
    assert total(text) == ["casa: 5,00", "total: 5,00", "linhas ignoradas: 4"]


def test_lines_without_four_columns(total):
    text = "2026-01-01,a,casa,5\n2026-01-01,b,casa\n2026-01-01,c,casa,9,5\nabc\n"
    assert total(text) == ["casa: 5,00", "total: 5,00", "linhas ignoradas: 3"]


def test_a_dot_does_not_separate_the_cents(total):
    text = "2026-01-01,a,casa,5\n2026-01-01,b,casa,12.50\n"
    assert total(text) == ["casa: 5,00", "total: 5,00", "linhas ignoradas: 1"]


def test_blank_lines_are_not_ignored_lines(total):
    assert total("\n2026-01-01,a,casa,5\n  \n\n") == ["casa: 5,00", "total: 5,00"]


def test_one_month(total):
    text = "2026-03-01,a,casa,5\n2026-04-01,b,casa,7\n2025-03-01,c,casa,9\n2026-13-01,d,casa,1\n"
    expected = ["casa: 5,00", "total: 5,00", "linhas ignoradas: 1"]
    assert total(text, "--mes", "2026-03") == expected


def test_nothing_to_sum(total):
    assert total("") == ["Nenhum gasto."]
    assert total("2026-03-01,a,casa,5\n", "--mes", "2026-04") == ["Nenhum gasto."]


def test_a_file_with_bom_and_commas_in_the_text(total):
    text = '2026-01-01,"Pão, leite",casa,5\n'
    assert total(text, encoding="utf-8-sig") == ["casa: 5,00", "total: 5,00"]


def test_a_file_that_does_not_exist(tmp_path):
    assert run(tmp_path, "gastos.py", "x.csv") == (1, "", "erro: arquivo não encontrado")
