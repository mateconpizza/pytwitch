# player.py

"""Play video URLs using an available external media player."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING
from typing import Any

if TYPE_CHECKING:
    from collections.abc import Sequence

import sh


class Player(StrEnum):
    MPV = 'mpv'
    VLC = 'vlc'
    SMPLAYER = 'smplayer'
    DRAGON = 'dragon'
    MPLAYER = 'mplayer'
    FFPLAY = 'ffplay'


@dataclass(frozen=True, slots=True)
class PlayerSpec:
    name: Player
    executable: str


# Player detection priority.
PLAYER_SPECS = (
    PlayerSpec(Player.MPV, 'mpv'),
    PlayerSpec(Player.VLC, 'vlc'),
    PlayerSpec(Player.SMPLAYER, 'smplayer'),
    PlayerSpec(Player.MPLAYER, 'mplayer'),
    PlayerSpec(Player.DRAGON, 'dragon'),
    PlayerSpec(Player.FFPLAY, 'ffplay'),
)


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


def play_video(url: str, player: Player | str | None = None, *, extra_args: Sequence[str] = ()) -> Any:
    """Play a video URL in the background.

    Args:
        url: Video or stream URL.
        player: Preferred player; automatically detected when omitted.
        extra_args: Additional arguments passed to the selected player.

    Returns:
        The background RunningCommand instance from sh.

    Raises:
        ValueError: If the URL is empty or the player is unsupported.
        PlayerNotFoundError: If no suitable player is installed.
    """
    if not url or not url.strip():
        err = 'video URL cannot be empty'
        raise ValueError(err)

    if isinstance(extra_args, str):
        err = 'extra_args must be a sequence of arguments, not a string'
        raise TypeError(err)

    spec = resolve_player(player)
    executable = shutil.which(spec.executable)

    if executable is None:
        err = f'{spec.executable!r} is not available'
        raise PlayerNotFoundError(err)

    command = sh.Command(executable)
    return command(*extra_args, url)
