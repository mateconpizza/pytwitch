# twitch.content.py

from __future__ import annotations

from typing import Any

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field
from pyselector.colors import ColorName
from pyselector.markup import PangoMarkup

from twitch import fmt
from twitch.constants import MIDDLE_DOT
from twitch.constants import TITLE_MAX_LENGTH
from twitch.menu import opts
from twitch.models import Renderable


class FollowedContentClip(BaseModel, Renderable):
    model_config = ConfigDict(extra='ignore')

    id: str
    broadcaster_id: str
    broadcaster_name: str
    created_at: str
    creator_id: str
    creator_name: str
    duration: float
    embed_url: str
    game_id: str
    language: str
    thumbnail_url: str
    title: str
    url: str
    video_id: str
    view_count: int
    vod_offset: int | None
    is_featured: bool = False
    render: opts.Render = Field(default_factory=opts.Render, exclude=True)
    playable: bool = Field(default=True, exclude=True)
    watched: bool = Field(default=False, exclude=True)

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
    def header(self) -> str:
        title = fmt.short(self.title, TITLE_MAX_LENGTH)
        seconds = int(self.duration)
        minutes, seconds = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)

        duration = f'{hours}:{minutes:02d}:{seconds:02d}' if hours else f'{minutes}:{seconds:02d}'

        return f'{self.creator_name} {MIDDLE_DOT} {title} {MIDDLE_DOT} on {self.broadcaster_name} ({duration})'

    @property
    def title_fmt(self) -> str:
        return self._span(
            fmt.short(self.title, TITLE_MAX_LENGTH),
            size=PangoMarkup.Size.MEDIUM,
            foreground=ColorName.WHITE if not self.watched else ColorName.LIGHT_GREY,
            weight=PangoMarkup.Weight.BOLD,
        )

    @property
    def creator_fmt(self) -> str:
        return self._span(
            self.creator_name,
            foreground=ColorName.CYAN if not self.watched else ColorName.LIGHT_GREY,
            weight=PangoMarkup.Weight.BOLD,
        )

    @property
    def broadcaster_fmt(self) -> str:
        return self._span(
            f'on {self.broadcaster_name}',
            foreground=ColorName.LIGHT_GREY,
        )

    @property
    def viewers_fmt(self) -> str:
        return self._span(
            f'{fmt.number(self.view_count)} views',
            size=PangoMarkup.Size.MEDIUM,
            foreground=ColorName.RED if not self.watched else ColorName.LIGHT_GREY,
        )

    @property
    def duration_fmt(self) -> str:
        seconds = int(self.duration)
        minutes, seconds = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)

        duration = f'{hours}:{minutes:02d}:{seconds:02d}' if hours else f'{minutes}:{seconds:02d}'

        return self._span(
            duration,
            size=PangoMarkup.Size.MEDIUM,
            foreground=ColorName.YELLOW if not self.watched else ColorName.LIGHT_GREY,
        )

    @property
    def item_id(self) -> str:
        return self._span(
            self.key,
            size=PangoMarkup.Size.SMALL,
            foreground=ColorName.LIGHT_GREY,
        )

    @property
    def created_date(self) -> str:
        return self._span(
            fmt.date(self.created_at),
            size=PangoMarkup.Size.MEDIUM,
            foreground=ColorName.YELLOW if not self.watched else ColorName.LIGHT_GREY,
        )

    @property
    def featured_fmt(self) -> str:
        return self._span(
            '[ PLAYED ]' if self.watched else '[FEATURED]' if self.is_featured else '',
            size=PangoMarkup.Size.SMALL,
            foreground=ColorName.GREEN if not self.watched else ColorName.LIGHT_GREY,
            weight=PangoMarkup.Weight.BOLD,
            font_variant=PangoMarkup.FontVariant.ALL_SMALL_CAPS,
        )

    def thumbnail(self, width: int = 640, height: int = 360) -> str:
        return self.thumbnail_url

    def __str__(self) -> str:
        metadata = ' · '.join(
            (
                self.duration_fmt,
                self.viewers_fmt,
                self.creator_fmt,
                self.broadcaster_fmt,
            )
        )

        parts = [
            self.created_date,
            self.featured_fmt,
            self.title_fmt,
            metadata,
        ]

        return ' '.join(part for part in parts if part)


class FollowedContentVideo(BaseModel, Renderable):
    model_config = ConfigDict(extra='ignore')

    id: str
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
    duration: str
    description: str
    created_at: str
    render: opts.Render = Field(default_factory=opts.Render, exclude=True)
    playable: bool = Field(default=True, exclude=True)
    watched: bool = Field(default=False, exclude=True)

    @property
    def key(self) -> str:
        return self.id[:10]

    @property
    def name(self) -> str:
        return self.user_name

    @property
    def title_fmt(self) -> str:
        return self._span(
            fmt.short(self.title, TITLE_MAX_LENGTH),
            size=PangoMarkup.Size.MEDIUM,
            foreground=ColorName.WHITE if not self.watched else ColorName.LIGHT_GREY,
            weight=PangoMarkup.Weight.BOLD if not self.watched else PangoMarkup.Weight.LIGHT,
        )

    @property
    def user_fmt(self) -> str:
        return self._span(
            self.user_name,
            foreground=ColorName.CYAN if not self.watched else ColorName.LIGHT_GREY,
            weight=PangoMarkup.Weight.BOLD if not self.watched else PangoMarkup.Weight.LIGHT,
        )

    @property
    def type_fmt(self) -> str:
        return self._span(
            f'[{self.type.upper()}]' if not self.watched else '[ PLAYED ]',
            size=PangoMarkup.Size.SMALL,
            foreground=ColorName.GREY,
            weight=PangoMarkup.Weight.BOLD if not self.watched else PangoMarkup.Weight.LIGHT,
        )

    @property
    def viewers_fmt(self) -> str:
        return self._span(
            f'{fmt.number(self.view_count)} views',
            size=PangoMarkup.Size.MEDIUM,
            foreground=ColorName.RED if not self.watched else ColorName.LIGHT_GREY,
        )

    @property
    def duration_fmt(self) -> str:
        return self._span(
            self.duration,
            size=PangoMarkup.Size.MEDIUM,
            foreground=ColorName.YELLOW if not self.watched else ColorName.LIGHT_GREY,
        )

    @property
    def item_id(self) -> str:
        return self._span(
            self.key,
            size=PangoMarkup.Size.SMALL,
            foreground=ColorName.LIGHT_GREY,
        )

    @property
    def created_at_fmt(self) -> str:
        return self._span(
            fmt.date(self.created_at),
            size=PangoMarkup.Size.MEDIUM,
            weight=PangoMarkup.Weight.BOLD if not self.watched else PangoMarkup.Weight.LIGHT,
            foreground=ColorName.YELLOW if not self.watched else ColorName.LIGHT_GREY,
        )

    @property
    def published_fmt(self) -> str:
        return self._span(
            fmt.date(self.published_at),
            size=PangoMarkup.Size.MEDIUM,
            foreground=ColorName.YELLOW if not self.watched else ColorName.LIGHT_GREY,
        )

    def __str__(self) -> str:
        metadata = ' · '.join(
            (
                self.type_fmt,
                self.duration_fmt,
                self.viewers_fmt,
                self.user_fmt,
            )
        )

        parts = (
            self.published_fmt,
            self.title_fmt,
            metadata,
        )

        return ' '.join(parts)
