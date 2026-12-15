# local.py
from __future__ import annotations

import logging
from dataclasses import asdict
from dataclasses import dataclass
from typing import Any
from typing import Protocol

from pyselector.colors import Color
from pyselector.markup import PangoSpan

from twitch import fmt
from twitch.constants import LIVE_ICON_LOCAL
from twitch.models import EXCLUDED_FIELDS
from twitch.models.category import Game
from twitch.models.streams import FollowedStream

logger = logging.getLogger(__name__)


class LocalItem(Protocol):
    @property
    def id(self) -> str | int: ...

    @property
    def name(self) -> str: ...

    def asdict(self) -> dict[str, Any]: ...


@dataclass
class LocalFollowed:
    broadcaster_id: str
    broadcaster_login: str
    broadcaster_name: str
    added_at: str
    markup: bool = True
    live: bool = False
    playable: bool = False
    ansi: bool = False

    @property
    def id(self) -> str:
        return self.broadcaster_id

    @property
    def name(self) -> str:
        return self.broadcaster_name

    @property
    def local(self) -> bool:
        return True

    @property
    def user_id(self) -> str:
        return self.broadcaster_id

    def asdict(self) -> dict[str, Any]:
        return {key: value for key, value in asdict(self).items() if key not in EXCLUDED_FIELDS}

    @property
    def icon(self) -> str:
        return str(
            PangoSpan(
                LIVE_ICON_LOCAL,
                foreground=Color.red() if self.live else Color.grey(),
                fg_ansi='red' if self.live else 'grey',
                size='large',
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    def status(self) -> str:
        return str(
            PangoSpan(
                'offline',
                foreground=Color.grey(),
                fg_ansi='grey',
                size='x-large',
                sub=True,
                alpha='45%',
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    def __str__(self) -> str:
        user = str(
            PangoSpan(
                self.broadcaster_name,
                weight='bold',
                foreground=Color.white(),
                fg_ansi='white',
                size='large',
                markup=self.markup,
                ansi=self.ansi,
            )
        )
        return f'{user} {self.icon} {self.status()}'


@dataclass
class LocalStreamFollowed(FollowedStream):
    @property
    def live_icon(self) -> str:
        return str(
            PangoSpan(
                LIVE_ICON_LOCAL,
                foreground=Color.red(),
                fg_ansi='red',
                size='large' if self.live else 'small',
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    def __str__(self) -> str:
        user = str(
            PangoSpan(
                self.name,
                weight='bold',
                foreground=Color.dark_blue(),
                fg_ansi='dark_blue',
                size='large',
                markup=self.markup,
                ansi=self.ansi,
            )
        )
        output = f'{user} {self.live_icon} {self.viewers_fmt} '
        output += f'{self.title_str} {self.live_since} {self.category}'
        return output


@dataclass
class LocalGameFollowed(Game):
    added_at: str = ''

    @property
    def name_str(self) -> str:
        name = fmt.sanitize(self.name)
        return str(
            PangoSpan(
                name,
                foreground=Color.dark_blue(),
                fg_ansi='dark_blue',
                weight='bold',
                size='medium',
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    def asdict(self) -> dict[str, Any]:
        return {key: value for key, value in asdict(self).items() if key not in EXCLUDED_FIELDS}

    def __str__(self) -> str:
        return self.name_str
