# local.py
from __future__ import annotations

import logging
from typing import Self

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field
from pyselector.colors import ColorName
from pyselector.markup import PangoMarkup

import twitch.fmt
from twitch import fmt
from twitch.constants import LIVE_ICON_LOCAL
from twitch.constants import Icons
from twitch.models import Renderable
from twitch.models.category import Game
from twitch.models.streams import FollowedStream
from twitch.opts import RenderOpts

logger = logging.getLogger(__name__)


class LocalFollowedChannel(BaseModel, Renderable):
    model_config = ConfigDict(extra='ignore')

    broadcaster_id: str
    broadcaster_login: str
    broadcaster_name: str
    followed_at: str
    render: RenderOpts = Field(default_factory=lambda: RenderOpts(markup=False), exclude=True)
    live: bool = Field(default=False, exclude=True)
    playable: bool = Field(default=False, exclude=True)
    followed: bool | None = Field(default=None, exclude=True)

    @property
    def name(self) -> str:
        return self.broadcaster_name

    @property
    def id(self) -> str:
        return self.broadcaster_id

    @property
    def local(self) -> bool:
        return True

    @property
    def user_id(self) -> str:
        return self.broadcaster_id

    @property
    def icon(self) -> str:
        color = ColorName.RED if self.live else ColorName.GREY
        return self._span(
            LIVE_ICON_LOCAL,
            foreground=color,
            size=PangoMarkup.Size.MEDIUM,
        )

    def status(self) -> str:
        return self._span(
            'offline',
            font_variant=PangoMarkup.FontVariant.ALL_SMALL_CAPS,
            weight=PangoMarkup.Weight.BOLD,
            foreground=ColorName.LIGHT_GREY,
            size=PangoMarkup.Size.MEDIUM,
            alpha='85%',
        )

    def __str__(self) -> str:
        user = self._span(
            self.broadcaster_name,
            weight=PangoMarkup.Weight.BOLD,
            foreground=ColorName.WHITE,
            size=PangoMarkup.Size.LARGE,
        )
        return f'{user} {self.icon} {self.status()}'


class LocalStreamFollowed(FollowedStream):
    @property
    def live_icon(self) -> str:
        return self._span(
            LIVE_ICON_LOCAL,
            foreground=ColorName.RED,
            size=PangoMarkup.Size.LARGE if self.live else PangoMarkup.Size.SMALL,
        )

    def with_render(self, render: RenderOpts) -> Self:
        return self.model_copy(update={'render': render})

    def __str__(self) -> str:
        user = self._span(
            self.name,
            weight=PangoMarkup.Weight.BOLD,
            foreground=ColorName.DARK_BLUE,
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
            foreground=ColorName.CYAN,
            weight=PangoMarkup.Weight.BOLD,
            size=PangoMarkup.Size.MEDIUM,
        )

    def __str__(self) -> str:
        if not self.followed_at:
            return self.name_str

        formatted_date = fmt.sanitize(twitch.fmt.date(self.followed_at))
        sep = self._span(
            Icons.SEPARATOR,
            foreground=ColorName.LIGHT_GREY,
        )
        meta = self._span(
            f'followed {formatted_date}',
            size=PangoMarkup.FontSize.SMALL,
            foreground=ColorName.LIGHT_GREY,
        )
        since = self._span(
            f'({fmt.calculate_live_time(self.followed_at)})',
            foreground=ColorName.LIGHT_GREY,
            size=PangoMarkup.FontSize.X_SMALL,
        )

        return f'{self.name_str}{sep}{meta} {since}'
