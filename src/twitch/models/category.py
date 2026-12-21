# category.py

from __future__ import annotations

from collections.abc import Mapping  # noqa: TC003
from dataclasses import dataclass

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field
from pyselector.colors import ColorName
from pyselector.markup import PangoMarkup

from twitch import fmt
from twitch.constants import LIVE_ICON
from twitch.models import Renderable
from twitch.models.channels import FollowedChannelInfo  # noqa: TC001
from twitch.models.streams import FollowedStream  # noqa: TC001
from twitch.opts import RenderOpts


@dataclass(frozen=True, slots=True)
class GameRef:
    game_id: str
    game_name: str


class Category(BaseModel, Renderable):
    model_config = ConfigDict(extra='ignore')

    id: str
    name: str
    channels: Mapping[str, FollowedStream | FollowedChannelInfo]
    render: RenderOpts = Field(default_factory=lambda: RenderOpts(markup=False), exclude=True)
    playable: bool = Field(default=False, exclude=True)

    def __hash__(self) -> int:
        return hash(self.name)

    def channels_live(self) -> int:
        return sum(1 for channel in self.channels.values() if channel.live)

    def total_viewers(self) -> int:
        return sum(channel.viewer_count for channel in self.channels.values())

    def live(self) -> bool:
        return self.channels_live() > 0

    def total_viewers_fmt(self) -> str:
        if self.channels_live() == 0:
            return ''
        return fmt.number(self.total_viewers())

    def total_channels(self) -> int:
        return len(self.channels)

    def viewers_fmt(self) -> str:
        if self.channels_live() == 0:
            return ''

        return self._span(
            f'{fmt.number(self.total_viewers())} viewers',
            font_variant=PangoMarkup.FontVariant.SMALL_CAPS,
            size=PangoMarkup.Size.SMALL,
            weight=PangoMarkup.Weight.BOLD,
            foreground=ColorName.YELLOW,
        )

    @property
    def online_fmt(self) -> str:
        nlive = self.channels_live()
        if nlive == 0:
            return ''

        return self._span(
            f'{LIVE_ICON} {nlive} users',
            foreground=ColorName.RED,
            size=PangoMarkup.Size.MEDIUM,
            weight=PangoMarkup.Weight.HEAVY,
        )

    def offline_fmt(self) -> str:
        return self._span(
            f'{LIVE_ICON} Offline',
            foreground=ColorName.GREY,
            size=PangoMarkup.Size.X_LARGE,
            sub=True,
            alpha='45%',
        )

    @property
    def name_fmt(self) -> str:
        return self._span(
            fmt.sanitize(self.name),
            foreground=ColorName.CYAN,
            weight=PangoMarkup.Weight.BOLD,
            size=PangoMarkup.Size.LARGE,
        )

    def online_str(self) -> str:
        return f'{self.name_fmt} {self.online_fmt} {self.viewers_fmt()}'

    def offline_str(self) -> str:
        return f'{self.name_fmt} {self.offline_fmt()}'

    def __str__(self) -> str:
        return self.online_str() if self.live() else self.offline_str()


class Game(BaseModel, Renderable):
    model_config = ConfigDict(extra='ignore')

    id: str
    name: str
    box_art_url: str
    igdb_id: str | None = None
    render: RenderOpts = Field(default_factory=RenderOpts, exclude=True)

    @property
    def name_str(self) -> str:
        return self._span(
            fmt.sanitize(self.name),
            weight=PangoMarkup.Weight.BOLD,
            size=PangoMarkup.Size.MEDIUM,
        )

    def __str__(self) -> str:
        return self.name_str
