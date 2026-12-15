# twitch.content.py

from __future__ import annotations

from typing import Any

from pydantic.dataclasses import dataclass
from pyselector.colors import ColorName
from pyselector.markup import PangoMarkup
from pyselector.markup import PangoSpan

from twitch import fmt
from twitch.constants import TITLE_MAX_LENGTH


@dataclass
class FollowedContentClip:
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
    markup: bool = True
    playable: bool = True
    ansi: bool = False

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
        title = fmt.sanitize(fmt.short(self.title, TITLE_MAX_LENGTH))
        return str(
            PangoSpan(
                title,
                size=PangoMarkup.Size.MEDIUM,
                foreground=ColorName.WHITE.hex,
                fg_ansi=ColorName.WHITE,
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    @property
    def viewers_fmt(self) -> str:
        viewers = f'views: {fmt.number(self.view_count)}'
        return str(
            PangoSpan(
                viewers,
                size=PangoMarkup.Size.MEDIUM,
                weight=PangoMarkup.Weight.LIGHT,
                foreground=ColorName.RED.hex,
                fg_ansi=ColorName.RED,
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    @property
    def duration_fmt(self) -> str:
        duration = f'duration: {self.duration}s'
        return str(
            PangoSpan(
                duration,
                size=PangoMarkup.Size.MEDIUM,
                weight=PangoMarkup.Weight.LIGHT,
                foreground=ColorName.YELLOW.hex,
                fg_ansi=ColorName.YELLOW,
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    @property
    def item_id(self) -> str:
        return str(
            PangoSpan(
                self.key,
                foreground=ColorName.GREY.hex,
                fg_ansi=ColorName.GREY,
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    @property
    def created_date(self) -> str:
        return str(
            PangoSpan(
                fmt.date(self.created_at),
                size=PangoMarkup.Size.MEDIUM,
                foreground=ColorName.YELLOW.hex,
                fg_ansi=ColorName.YELLOW,
                weight=PangoMarkup.Weight.BOLD,
                font_variant=PangoMarkup.FontVariant.ALL_SMALL_CAPS,
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    def __str__(self) -> str:
        id_and_date = f'{self.item_id} {self.created_date}'
        dur_and_viewers = f'{self.duration_fmt} {self.viewers_fmt}'
        return f'{id_and_date} {self.title_fmt} {dur_and_viewers}'


@dataclass
class FollowedContentVideo:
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
    markup: bool = True
    playable: bool = True
    ansi: bool = False

    @property
    def key(self) -> str:
        return self.stream_id[:4]

    @property
    def name(self) -> str:
        return self.user_name

    @property
    def title_fmt(self) -> str:
        title = fmt.sanitize(fmt.short(self.title, TITLE_MAX_LENGTH))
        return str(
            PangoSpan(
                title,
                size=PangoMarkup.Size.MEDIUM,
                foreground=ColorName.GREY.hex,
                fg_ansi=ColorName.WHITE,
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    @property
    def viewers_fmt(self) -> str:
        viewers = fmt.number(self.view_count)
        return str(
            PangoSpan(
                viewers,
                size=PangoMarkup.Size.MEDIUM,
                weight=PangoMarkup.Weight.LIGHT,
                foreground=ColorName.RED.hex,
                fg_ansi=ColorName.RED,
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    @property
    def duration_fmt(self) -> str:
        return str(
            PangoSpan(
                self.duration,
                size=PangoMarkup.Size.MEDIUM,
                weight=PangoMarkup.Weight.LIGHT,
                foreground=ColorName.YELLOW.hex,
                fg_ansi=ColorName.YELLOW,
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    @property
    def item_id(self) -> str:
        return str(
            PangoSpan(
                self.key,
                size=PangoMarkup.Size.SMALL,
                foreground=ColorName.GREY.hex,
                fg_ansi=ColorName.GREY,
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    @property
    def created_at_fmt(self) -> str:
        return str(
            PangoSpan(
                fmt.date(self.created_at),
                size=PangoMarkup.Size.MEDIUM,
                weight=PangoMarkup.Weight.BOLD,
                foreground=ColorName.YELLOW.hex,
                fg_ansi=ColorName.YELLOW,
                font_variant=PangoMarkup.FontVariant.ALL_SMALL_CAPS,
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    @property
    def published_fmt(self) -> str:
        return fmt.date(self.published_at)

    def __str__(self) -> str:
        id_and_date = f'{self.item_id} {self.created_at_fmt}'
        return f'{id_and_date} {self.title_fmt} {self.duration_fmt} {self.viewers_fmt}'
