"""The comments with what the agents used."""

import pytest

from workflows.new_feature.usage import NOTE, total_text, use_of


def call(step, tokens=1000, cost=0.5, model="sonnet"):
    return {
        "step": step,
        "model": model,
        "input_tokens": tokens,
        "cached_tokens": tokens * 10,
        "output_tokens": tokens // 10,
        "cost_usd": cost,
    }


def rows(text):
    lines = [line.strip("| ").split(" | ") for line in text.splitlines() if line.startswith("|")]
    return [
        (name, [int(number.replace(",", "")) for number in numbers], float(dollars.split()[1]))
        for name, *numbers, dollars in lines[2:]
    ]


def test_each_call_is_in_one_line_and_the_lines_add_up_to_the_total():
    calls = [
        call("design", model="opus"),
        call("base"),
        call("part-1-tests"),
        call("part-1-work", 2000, 1.25, "haiku"),
        call("part-10-work", 7),
        call("something-new", 3),
    ]
    text = total_text(calls, [f"RSE-{number}" for number in range(2, 12)])
    found = rows(text)
    assert len(found) == 11
    assert found[0] == ("Part 1, RSE-2", [3000, 30000, 300], 1.75)
    assert found[1] == ("Part 2, RSE-3", [0, 0, 0], 0)
    assert found[9][1] == [7, 70, 0]
    assert found[10] == ("Shared work, such as the design", [2003, 20030, 200], 1.5)
    assert "about US$ 3.75. " + NOTE in text
    assert "- Input tokens: 5,010, and 50,100 more from the cache" in text
    assert "- Output tokens: 500" in text
    assert "- Models: opus, sonnet, haiku" in text


def test_equal_calls_of_different_steps_are_all_counted():
    text = total_text([call("design"), call("design"), call("part-1-work")], ["RSE-2"])
    assert [dollars for *_, dollars in rows(text)] == [0.5, 1.0]


@pytest.mark.parametrize("cost", [0.004, 0.005, 0.006, 0.333333])
def test_rounding_does_not_break_the_sum(cost):
    calls = [call(f"part-{number}-work", cost=cost) for number in range(1, 4)]
    text = total_text([*calls, call("design", cost=cost)], ["RSE-2", "RSE-3", "RSE-4"])
    total = float(text.split("about US$ ")[1].split(". ")[0])
    assert total == pytest.approx(sum(dollars for *_, dollars in rows(text)))


def test_work_without_parts_has_no_table():
    text = total_text([call("fix"), call("reproduce")], [])
    assert text.startswith(f"**What this work used:** about US$ 1.00. {NOTE}")
    assert "|" not in text


def test_a_run_without_calls_used_nothing():
    use = use_of([])
    assert (use.input, use.cached, use.output, use.cents) == (0, 0, 0, 0)
