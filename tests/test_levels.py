"""The level of a part comes from the script, and not from an agent."""

import pytest

from workflows.new_feature.levels import QUESTIONS, classify, modules


def part(files=1, criteria=1, **answers):
    return {
        "modules": [f"m{number}.py" for number in range(files)],
        "criteria": list(range(criteria)),
        **dict.fromkeys(QUESTIONS, False),
        **answers,
    }


@pytest.mark.parametrize(
    ("given", "risks", "level"),
    [
        (part(), [], "simple"),
        (part(criteria=3), [], "simple"),
        (part(criteria=4), [], "medium"),
        (part(files=2), [], "medium"),
        (part(hard_algorithm=True), [], "complex"),
        (part(concurrency=True), [], "medium"),
        (part(security=True), [], "medium"),
        (part(user_data=True), [], "medium"),
        (part(), ["no old test passes"], "medium"),
        # Many risks raise only one level, and nothing is above complex.
        (part(security=True, user_data=True), ["no old test passes"], "medium"),
        (part(files=2, security=True), [], "complex"),
        (part(hard_algorithm=True, security=True), [], "complex"),
    ],
)
def test_the_level(given, risks, level):
    assert classify(given, risks)[0] == level


def test_it_says_why():
    given = part(files=2, criteria=1, hard_algorithm=True, user_data=True)
    assert classify(given, ["changes setup.py"])[1] == (
        "2 modules; 1 criterion; a hard algorithm; risk: data of the user, changes setup.py"
    )


def test_tests_and_documents_are_not_modules_and_the_same_name_counts_once():
    names = ["`app.py`", "./app.py", "core/", "tests/test_app.py", "app_test.py", "tests"]
    names += ["README.md", "docs/guide.txt", "docs"]
    assert modules({"modules": names}) == {"app.py", "core"}
