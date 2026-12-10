# local.py
from __future__ import annotations

import logging
from dataclasses import asdict
from dataclasses import dataclass
from typing import Any

from pyselector.colors import Color
from pyselector.markup import PangoSpan

from twitch.constants import LIVE_ICON
from twitch.models.streams import FollowedStream

logger = logging.getLogger(__name__)

EXCLUDED_FIELDS = {'ansi', 'live', 'local', 'markup', 'playable'}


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
                LIVE_ICON,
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
