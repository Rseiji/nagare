"""Gives the board that is in the settings. Only this module knows which ones exist."""

from functools import cache

from workflows.engine import config, linear
from workflows.engine.board import Board, Provider, Stage
from workflows.engine.config import SettingsError

PROVIDERS = {item.name: item for item in (linear.PROVIDER,)}


def connect() -> Board:
    states = config.load()["board"]["states"]
    return _connect(provider(), tuple(states[stage.value] for stage in Stage))


@cache
def _connect(chosen: Provider, states: tuple[str, ...]) -> Board:
    """One connection for the whole command."""
    return chosen.connect(dict(zip(Stage, states, strict=True)))


def needs() -> tuple[tuple[str, str], ...]:
    """What a workflow does in the board, by the names of the service."""
    return provider().needs


def provider() -> Provider:
    name = config.load()["board"]["service"]
    if name not in PROVIDERS:
        raise SettingsError(
            f"{config.user_file()}: there is no board '{name}' in 'board.service'. "
            f"Use: {', '.join(PROVIDERS)}."
        )
    return PROVIDERS[name]
