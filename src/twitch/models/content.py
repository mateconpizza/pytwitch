# twitch.content.py

from __future__ import annotations

from typing import Any

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field
from pyselector.colors import ColorName
from pyselector.markup import PangoMarkup

from twitch import fmt
from twitch.constants import TITLE_MAX_LENGTH
from twitch.models import Renderable
from twitch.options import RenderOpts


class FollowedContentClip(BaseModel, Renderable):
    model_config = ConfigDict(extra='ignore')

    broadcaster_id: str
    broadcaster_name: str
    created_at: str
    creator_id: str
    creator_name: str
    duration: float
    embed_url: str
    game_id: str
    id: str
    language: str
    thumbnail_url: str
    title: str
    url: str
    video_id: str
    view_count: int
    vod_offset: int | None
    is_featured: bool = False
    render: RenderOpts = Field(default_factory=RenderOpts(), exclude=True)
    playable: bool = True

    @property
    def key(self) -> str:
        return self.id[:10]

    @property
    def user_id(self) -> str:
        return self.broadcaster_id

    @property
    def name(self) -> str:
        return self.creator_name

    @property
    def title_fmt(self) -> str:
        return self._span(
            fmt.sanitize(fmt.short(self.title, TITLE_MAX_LENGTH)),
            size=PangoMarkup.Size.MEDIUM,
            foreground=ColorName.WHITE.hex,
            fg_ansi=ColorName.WHITE,
        )

    @property
    def viewers_fmt(self) -> str:
        return self._span(
            f'views: {fmt.number(self.view_count)}',
            size=PangoMarkup.Size.MEDIUM,
            weight=PangoMarkup.Weight.LIGHT,
            foreground=ColorName.RED.hex,
            fg_ansi=ColorName.RED,
        )

    @property
    def duration_fmt(self) -> str:
        return self._span(
            f'duration: {self.duration}s',
            size=PangoMarkup.Size.MEDIUM,
            weight=PangoMarkup.Weight.LIGHT,
            foreground=ColorName.YELLOW.hex,
            fg_ansi=ColorName.YELLOW,
        )

    @property
    def item_id(self) -> str:
        return self._span(
            self.key,
            foreground=ColorName.LIGHT_GREY.hex,
            fg_ansi=ColorName.LIGHT_GREY,
        )

    @property
    def created_date(self) -> str:
        return self._span(
            fmt.date(self.created_at),
            size=PangoMarkup.Size.MEDIUM,
            foreground=ColorName.YELLOW.hex,
            fg_ansi=ColorName.YELLOW,
            weight=PangoMarkup.Weight.BOLD,
            font_variant=PangoMarkup.FontVariant.ALL_SMALL_CAPS,
        )

    def __str__(self) -> str:
        id_and_date = f'{self.item_id} {self.created_date}'
        dur_and_viewers = f'{self.duration_fmt} {self.viewers_fmt}'
        return f'{id_and_date} {self.title_fmt} {dur_and_viewers}'


class FollowedContentVideo(BaseModel, Renderable):
    model_config = ConfigDict(extra='ignore')

    user_id: str
    user_login: str
    user_name: str
    view_count: int
    viewable: str
    url: str
    type: str
    title: str
    thumbnail_url: str
    stream_id: str
    published_at: str
    muted_segments: Any
    language: str
    id: str
    duration: str
    description: str
    created_at: str
    render: RenderOpts = Field(default_factory=RenderOpts(), exclude=True)
    playable: bool = True

    @property
    def key(self) -> str:
        return self.stream_id[:4]

    @property
    def name(self) -> str:
        return self.user_name

    @property
    def title_fmt(self) -> str:
        return self._span(
            fmt.sanitize(fmt.short(self.title, TITLE_MAX_LENGTH)),
            size=PangoMarkup.Size.MEDIUM,
            foreground=ColorName.LIGHT_GREY.hex,
            fg_ansi=ColorName.WHITE,
        )

    @property
    def viewers_fmt(self) -> str:
        return self._span(
            fmt.number(self.view_count),
            size=PangoMarkup.Size.MEDIUM,
            weight=PangoMarkup.Weight.LIGHT,
            foreground=ColorName.RED.hex,
            fg_ansi=ColorName.RED,
        )

    @property
    def duration_fmt(self) -> str:
        return self._span(
            self.duration,
            size=PangoMarkup.Size.MEDIUM,
            weight=PangoMarkup.Weight.LIGHT,
            foreground=ColorName.YELLOW.hex,
            fg_ansi=ColorName.YELLOW,
        )

    @property
    def item_id(self) -> str:
        return self._span(
            self.key,
            size=PangoMarkup.Size.SMALL,
            foreground=ColorName.LIGHT_GREY.hex,
            fg_ansi=ColorName.LIGHT_GREY,
        )

    @property
    def created_at_fmt(self) -> str:
        return self._span(
            fmt.date(self.created_at),
            size=PangoMarkup.Size.MEDIUM,
            weight=PangoMarkup.Weight.BOLD,
            foreground=ColorName.YELLOW.hex,
            fg_ansi=ColorName.YELLOW,
            font_variant=PangoMarkup.FontVariant.ALL_SMALL_CAPS,
        )

    @property
    def published_fmt(self) -> str:
        return fmt.date(self.published_at)

    def __str__(self) -> str:
        id_and_date = f'{self.item_id} {self.created_at_fmt}'
        return f'{id_and_date} {self.title_fmt} {self.duration_fmt} {self.viewers_fmt}'
