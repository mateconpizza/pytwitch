# category.py

from __future__ import annotations

from collections.abc import Mapping  # noqa: TC003

from pydantic.dataclasses import dataclass
from pyselector.colors import ColorName
from pyselector.markup import PangoMarkup
from pyselector.markup import PangoSpan

from twitch import fmt
from twitch.constants import LIVE_ICON
from twitch.models.channels import FollowedChannelInfo  # noqa: TC001
from twitch.models.streams import FollowedStream  # noqa: TC001


@dataclass
class Category:
    id: str
    name: str
    channels: Mapping[str, FollowedStream | FollowedChannelInfo]
    markup: bool = True
    playable: bool = False
    ansi: bool = False

    def __hash__(self) -> int:
        return hash(self.name)

    def channels_live(self) -> int:
        return sum(1 for c in self.channels.values() if c.live)

    def total_viewers(self) -> int:
        return sum(c.viewer_count for c in self.channels.values())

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
        return str(
            PangoSpan(
                f'{fmt.number(self.total_viewers())} viewers',
                font_variant=PangoMarkup.FontVariant.SMALL_CAPS,
                size=PangoMarkup.Size.SMALL,
                weight=PangoMarkup.Weight.BOLD,
                foreground=ColorName.YELLOW.hex,
                fg_ansi=ColorName.YELLOW,
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    @property
    def online_fmt(self) -> str:
        nlive = self.channels_live()
        if nlive == 0:
            return ''
        live = f'{LIVE_ICON} {nlive} users'
        return str(
            PangoSpan(
                live,
                foreground=ColorName.RED.hex,
                fg_ansi=ColorName.RED,
                size=PangoMarkup.Size.MEDIUM,
                weight=PangoMarkup.Weight.HEAVY,
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    def offline_fmt(self) -> str:
        return str(
            PangoSpan(
                f'{LIVE_ICON} Offline',
                foreground=ColorName.GREY.hex,
                fg_ansi=ColorName.GREY,
                size=PangoMarkup.Size.X_LARGE,
                sub=True,
                alpha='45%',
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    @property
    def name_fmt(self) -> str:
        name = fmt.sanitize(self.name)
        return str(
            PangoSpan(
                name,
                weight=PangoMarkup.Weight.BOLD,
                size=PangoMarkup.Size.LARGE,
                fg_ansi=ColorName.CYAN,
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    def online_str(self) -> str:
        return f'{self.name_fmt} {self.online_fmt} {self.viewers_fmt()}'

    def offline_str(self) -> str:
        return f'{self.name_fmt} {self.offline_fmt()}'

    def __str__(self) -> str:
        return self.online_str() if self.live() else self.offline_str()


@dataclass
class Game:
    id: str
    name: str
    box_art_url: str
    igdb_id: str | None = None
    markup: bool = False
    ansi: bool = False

    @property
    def name_str(self) -> str:
        name = fmt.sanitize(self.name)
        return str(
            PangoSpan(
                name,
                weight=PangoMarkup.Weight.BOLD,
                size=PangoMarkup.Size.MEDIUM,
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    def __str__(self) -> str:
        return self.name_str
