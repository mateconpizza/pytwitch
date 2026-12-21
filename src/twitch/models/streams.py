# streams.py

from __future__ import annotations

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field
from pyselector.colors import ColorName
from pyselector.markup import PangoMarkup

from twitch import fmt
from twitch.api import TWITCH_CHAT_BASE_URL
from twitch.api import TWITCH_STREAM_BASE_URL
from twitch.constants import LIVE_ICON
from twitch.constants import TITLE_MAX_LENGTH
from twitch.models import Renderable
from twitch.opts import RenderOpts


class FollowedStream(BaseModel, Renderable):
    model_config = ConfigDict(extra='ignore')

    id: str
    game_id: str
    game_name: str
    is_mature: bool
    language: str
    started_at: str
    tag_ids: list[str] | None
    tags: list[str] | None
    thumbnail_url: str
    title: str
    type: str
    user_id: str
    user_login: str
    user_name: str
    viewer_count: int
    render: RenderOpts = Field(default_factory=RenderOpts, exclude=True)
    local: bool = Field(default=False, exclude=True)
    playable: bool = Field(default=True, exclude=True)
    live: bool = Field(default=True, exclude=True)
    followed: bool | None = Field(default=None, exclude=True)

    def __hash__(self) -> int:
        return hash((self.id, self.name))

    @property
    def name(self) -> str:
        return self.user_name

    @property
    def name_str(self) -> str:
        return self._span(
            self.name,
            weight=PangoMarkup.Weight.BOLD,
            foreground=ColorName.CYAN.hex,
            fg_ansi=ColorName.CYAN,
        )

    @property
    def title_str(self) -> str:
        title = fmt.short(self.title.strip() or 'Untitled stream', TITLE_MAX_LENGTH)
        return self._span(
            fmt.sanitize(title) if self.render.markup else title,
            size=PangoMarkup.Size.MEDIUM,
            foreground=ColorName.WHITE.hex,
            fg_ansi=ColorName.WHITE,
        )

    @property
    def mature_badge(self) -> str:
        if not self.is_mature:
            return ''
        return self._span(
            '[18+]',
            weight=PangoMarkup.Weight.BOLD,
            foreground=ColorName.DARK_RED.hex,
            fg_ansi=ColorName.DARK_RED,
            size=PangoMarkup.Size.SMALL,
        )

    @property
    def live_since(self) -> str:
        since = fmt.calculate_live_time(self.started_at)
        return self._span(
            f'({since})',
            foreground=ColorName.LIGHT_GREY.hex,
            fg_ansi=ColorName.LIGHT_GREY,
            style=PangoMarkup.FontStyle.ITALIC,
            size=PangoMarkup.Size.SMALL,
            alpha='45%',
        )

    @property
    def live_icon(self) -> str:
        return self._span(
            LIVE_ICON,
            foreground=ColorName.RED.hex,
            fg_ansi=ColorName.RED,
            size=PangoMarkup.FontSize.MEDIUM,
        )

    @property
    def viewers_fmt(self) -> str:
        return self._span(
            fmt.number(self.viewer_count),
            size=PangoMarkup.FontSize.MEDIUM,
            weight=PangoMarkup.FontWeight.BOLD,
            foreground=ColorName.RED.hex,
            fg_ansi=ColorName.RED,
            font_variant=PangoMarkup.FontVariant.ALL_SMALL_CAPS,
        )

    @property
    def url(self) -> str:
        return str(TWITCH_STREAM_BASE_URL.join(self.user_login))

    @property
    def category(self) -> str:
        game = fmt.sanitize(self.game_name) if self.render.markup else self.game_name
        return self._span(
            game,
            foreground=ColorName.YELLOW.hex,
            fg_ansi=ColorName.YELLOW,
            weight=PangoMarkup.Weight.BOLD,
            size=PangoMarkup.Size.MEDIUM,
            font_variant=PangoMarkup.FontVariant.ALL_SMALL_CAPS,
        )

    @property
    def chat(self) -> str:
        return str(TWITCH_CHAT_BASE_URL.join(f'{self.user_login}/chat'))

    def thumbnail(self, width: int = 640, height: int = 360) -> str:
        return self.thumbnail_url.replace('{width}', str(width)).replace('{height}', str(height))

    def __str__(self) -> str:
        parts = (
            self.name_str,
            self.live_icon,
            self.viewers_fmt,
            self.title_str,
            self.live_since,
            self.category,
            self.mature_badge,
        )
        return ' '.join(p for p in parts if p)
