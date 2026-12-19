# local.py
from __future__ import annotations

import logging
from typing import Any
from typing import Protocol
from typing import Self

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field
from pyselector.colors import ColorName
from pyselector.markup import PangoMarkup

from twitch import fmt
from twitch.constants import LIVE_ICON_LOCAL
from twitch.models import EXCLUDED_FIELDS
from twitch.models import Renderable
from twitch.models.category import Game
from twitch.models.streams import FollowedStream
from twitch.options import RenderOpts

logger = logging.getLogger(__name__)


class LocalItem(Protocol):
    @property
    def id(self) -> str | int: ...

    @property
    def name(self) -> str: ...

    def asdict(self) -> dict[str, Any]: ...


class LocalFollowedChannel(BaseModel, Renderable):
    model_config = ConfigDict(extra='ignore')

    broadcaster_id: str
    broadcaster_login: str
    broadcaster_name: str
    followed_at: str
    render: RenderOpts = Field(default_factory=lambda: RenderOpts(markup=False), exclude=True)
    live: bool = False
    playable: bool = False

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
        return self.model_dump(exclude=set(EXCLUDED_FIELDS))

    @property
    def icon(self) -> str:
        color = ColorName.RED if self.live else ColorName.GREY
        return self._span(
            LIVE_ICON_LOCAL,
            foreground=color.hex,
            fg_ansi=color,
            size=PangoMarkup.Size.MEDIUM,
        )

    def status(self) -> str:
        return self._span(
            'offline',
            font_variant=PangoMarkup.FontVariant.ALL_SMALL_CAPS,
            weight=PangoMarkup.Weight.BOLD,
            foreground=ColorName.LIGHT_GREY.hex,
            fg_ansi=ColorName.LIGHT_GREY,
            size=PangoMarkup.Size.MEDIUM,
            alpha='85%',
        )

    def __str__(self) -> str:
        user = self._span(
            self.broadcaster_name,
            weight=PangoMarkup.Weight.BOLD,
            foreground=ColorName.WHITE.hex,
            fg_ansi=ColorName.WHITE,
            size=PangoMarkup.Size.LARGE,
        )
        return f'{user} {self.icon} {self.status()}'


class LocalStreamFollowed(FollowedStream):
    @property
    def live_icon(self) -> str:
        return self._span(
            LIVE_ICON_LOCAL,
            foreground=ColorName.RED.hex,
            fg_ansi=ColorName.RED,
            size=PangoMarkup.Size.LARGE if self.live else PangoMarkup.Size.SMALL,
        )

    def with_render(self, render: RenderOpts) -> Self:
        return self.model_copy(update={'render': render})

    def __str__(self) -> str:
        user = self._span(
            self.name,
            weight=PangoMarkup.Weight.BOLD,
            foreground=ColorName.DARK_BLUE.hex,
            fg_ansi=ColorName.DARK_BLUE,
            size=PangoMarkup.Size.LARGE,
        )

        output = f'{user} {self.live_icon} {self.viewers_fmt} '
        output += f'{self.title_str} {self.live_since} {self.category}'
        return output


class LocalGameFollowed(Game):
    followed_at: str = ''

    @property
    def name_str(self) -> str:
        return self._span(
            fmt.sanitize(self.name),
            foreground=ColorName.DARK_BLUE.hex,
            fg_ansi=ColorName.DARK_BLUE,
            weight=PangoMarkup.Weight.BOLD,
            size=PangoMarkup.Size.MEDIUM,
        )

    def asdict(self) -> dict[str, Any]:
        return self.model_dump(exclude=set(EXCLUDED_FIELDS))

    def __str__(self) -> str:
        return self.name_str
