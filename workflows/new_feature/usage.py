"""The tokens and the estimated dollars of a run, as comments in its cards."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from workflows.engine.board import Board
from workflows.engine.flow import Context

NOTE = (
    "The dollars are an estimate of Claude Code. With a subscription, this is not what you pay. "
    "A call that passed the time limit is not counted, so the real use can be higher."
)


@dataclass(frozen=True)
class Use:
    input: int
    cached: int
    output: int
    cents: int
    """Whole cents, so that the lines of the feature add up to its total."""


def comment_part(board: Board, context: Context, code: str, number: int) -> None:
    """Write in the card of a part what its tests, its code and its corrections used."""
    body = _text("What this part used", _of_part(context.calls, number))
    board.comment(board.card(code), context.run_id, f"part-{number}-usage", body)


def comment_total(board: Board, context: Context, parts: Sequence[str] = ()) -> None:
    """Write in the main card what the run used. `parts` has the code of the card of each part."""
    body = total_text(context.calls, parts)
    board.comment(board.card(context.card), context.run_id, "usage", body)


def total_text(calls: list[dict[str, Any]], parts: Sequence[str]) -> str:
    if not parts:
        return _text("What this work used", calls)
    groups = [_of_part(calls, number) for number in range(1, len(parts) + 1)]
    steps = tuple(f"part-{number}-" for number in range(1, len(parts) + 1))
    shared = [call for call in calls if not call["step"].startswith(steps)]
    uses = [use_of(group) for group in [*groups, shared]]
    names = [f"Part {number}, {code}" for number, code in enumerate(parts, start=1)]
    lines = [
        f"| {name} | {use.input:,} | {use.cached:,} | {use.output:,} | {_dollars(use)} |"
        for name, use in zip([*names, "Shared work, such as the design"], uses, strict=True)
    ]
    table = [
        "| Work | Input tokens | From the cache | Output tokens | Estimate |",
        "| :- | -: | -: | -: | -: |",
        *lines,
    ]
    return _text("What this feature used", calls, _sum(uses)) + "\n\n" + "\n".join(table)


def use_of(calls: Iterable[dict[str, Any]]) -> Use:
    calls = list(calls)
    return Use(
        sum(call["input_tokens"] for call in calls),
        sum(call["cached_tokens"] for call in calls),
        sum(call["output_tokens"] for call in calls),
        round(sum(call["cost_usd"] for call in calls) * 100),
    )


def _of_part(calls: list[dict[str, Any]], number: int) -> list[dict[str, Any]]:
    return [call for call in calls if call["step"].startswith(f"part-{number}-")]


def _sum(uses: list[Use]) -> Use:
    return Use(
        sum(use.input for use in uses),
        sum(use.cached for use in uses),
        sum(use.output for use in uses),
        sum(use.cents for use in uses),
    )


def _text(title: str, calls: list[dict[str, Any]], use: Use | None = None) -> str:
    use = use or use_of(calls)
    models = ", ".join(dict.fromkeys(call["model"] for call in calls)) or "none"
    return (
        f"**{title}:** about {_dollars(use)}. {NOTE}\n\n"
        f"- Input tokens: {use.input:,}, and {use.cached:,} more from the cache\n"
        f"- Output tokens: {use.output:,}\n"
        f"- Models: {models}"
    )


def _dollars(use: Use) -> str:
    return f"US$ {use.cents / 100:,.2f}"
