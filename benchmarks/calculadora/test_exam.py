import pytest
from program import run


@pytest.mark.parametrize(
    ("sum_", "result"),
    [
        ("2 + 3 * 4", "14"),
        ("10 - 4 - 3", "3"),
        ("100 / 10 / 2", "5"),
        ("2+3*4-1", "13"),
    ],
)
def test_order_of_the_operators(tmp_path, sum_, result):
    assert run(tmp_path, "calc.py", sum_) == (0, result, "")


@pytest.mark.parametrize(("sum_", "result"), [("(2 + 3) * 4", "20"), ("((1 + 1) * (2 + 3))", "10")])
def test_parentheses(tmp_path, sum_, result):
    assert run(tmp_path, "calc.py", sum_) == (0, result, "")


@pytest.mark.parametrize(
    ("sum_", "result"), [("-3 + 5", "2"), ("2 * -(1 + 2)", "-6"), ("-4", "-4"), ("5 - -2", "7")]
)
def test_minus_sign(tmp_path, sum_, result):
    assert run(tmp_path, "calc.py", sum_) == (0, result, "")


@pytest.mark.parametrize(
    ("sum_", "result"),
    [
        ("6 / 2", "3"),
        ("1 / 3", "0.333333"),
        ("2 / 3", "0.666667"),
        ("0.1 + 0.2", "0.3"),
        ("1.5 * 2", "3"),
        ("1000000 * 10", "10000000"),
    ],
)
def test_format_of_the_result(tmp_path, sum_, result):
    assert run(tmp_path, "calc.py", sum_) == (0, result, "")


@pytest.mark.parametrize("sum_", ["1 / 0", "1 / (2 - 2)"])
def test_division_by_zero(tmp_path, sum_):
    assert run(tmp_path, "calc.py", sum_) == (1, "", "erro: divisão por zero")


@pytest.mark.parametrize("sum_", ["2 +", "2 $ 3", "(1", "", "2 3", "1)", "2 ** 3", "abs(1)"])
def test_invalid_sum(tmp_path, sum_):
    assert run(tmp_path, "calc.py", sum_) == (1, "", "erro: conta inválida")


@pytest.mark.parametrize("sum_", ["1 / 0 +", "1 / 0 )", "(1 / 0"])
def test_an_invalid_sum_that_divides_by_zero(tmp_path, sum_):
    assert run(tmp_path, "calc.py", sum_) == (1, "", "erro: conta inválida")


@pytest.mark.parametrize("sum_", ["--3", "5 - --2", "--(1 + 2)"])
def test_two_minus_signs(tmp_path, sum_):
    assert run(tmp_path, "calc.py", sum_) == (1, "", "erro: conta inválida")


def test_no_argument(tmp_path):
    assert run(tmp_path, "calc.py") == (2, "", 'uso: python calc.py "<conta>"')
