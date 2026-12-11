# player.py

"""Play video URLs using an available external media player."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

if TYPE_CHECKING:
    from collections.abc import Sequence


TWITCH_HOSTS = frozenset({'twitch.tv', 'www.twitch.tv'})


class Player(StrEnum):
    MPV = 'mpv'


@dataclass(frozen=True, slots=True)
class PlayerSpec:
    name: Player
    executable: str


# Player detection priority.
PLAYER_SPECS = (PlayerSpec(Player.MPV, 'mpv'),)


class PlayerNotFoundError(RuntimeError):
    """Raised when no suitable media player is available."""


def available_players() -> tuple[Player, ...]:
    """Return installed supported media players."""
    return tuple(spec.name for spec in PLAYER_SPECS if shutil.which(spec.executable) is not None)


PLAYERS = tuple(p.value for p in available_players())
PLAYERS_TEXT = '|'.join(PLAYERS) or 'none'


def resolve_player(player: Player | str | None = None) -> PlayerSpec:
    """Resolve an explicit player or select the first available one."""
    if player is not None:
        try:
            name = Player(player.lower() if isinstance(player, str) else player)
        except ValueError:
            supported = ', '.join(p.value for p in Player)
            err = f'unsupported player {player!r}; choose from: {supported}'
            raise ValueError(err) from None

        for spec in PLAYER_SPECS:
            if spec.name == name:
                if shutil.which(spec.executable) is None:
                    err = f'{spec.executable!r} is not installed or not in PATH'
                    raise PlayerNotFoundError(err)
                return spec

    for spec in PLAYER_SPECS:
        if shutil.which(spec.executable) is not None:
            return spec

    supported = ', '.join(p.value for p in Player)
    err = f'no supported media player found (supported: {supported})'
    raise PlayerNotFoundError(err)


def play_stream(
    url: str,
    player: Player | str | None = None,
    *,
    extra_args: Sequence[str] = (),
) -> subprocess.Popen[bytes]:
    """Play a Twitch URL in the background.

    Raises:
        ValueError: If the URL is not a Twitch URL.
        PlayerNotFoundError: If a required executable is missing.
    """
    if not url or not url.strip():
        err = 'video URL cannot be empty'
        raise ValueError(err)

    if isinstance(extra_args, str):
        err = 'extra_args must be a sequence of arguments, not a string'
        raise TypeError(err)

    parts = urlsplit(url)
    if parts.scheme != 'https' or parts.hostname not in TWITCH_HOSTS or not parts.path.strip('/'):
        msg = f'not a Twitch URL: {url!r}'
        raise ValueError(msg)

    spec = resolve_player(player)
    executable = shutil.which(spec.executable)

    if executable is None:
        err = f'{spec.executable!r} is not available'
        raise PlayerNotFoundError(err)

    return subprocess.Popen(
        [executable, *extra_args, url],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
