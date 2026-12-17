# twitch/models/channels.py

from __future__ import annotations

from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field
from pyselector.colors import ColorName
from pyselector.markup import PangoMarkup

from twitch import fmt
from twitch.api import TWITCH_API_BASE_URL
from twitch.api import TWITCH_CHAT_BASE_URL
from twitch.api import TWITCH_STREAM_BASE_URL
from twitch.constants import LIVE_ICON
from twitch.models import Renderable
from twitch.options import RenderOpts


class FollowedChannelInfo(BaseModel, Renderable):
    model_config = ConfigDict(extra='ignore')

    broadcaster_id: str
    broadcaster_login: str
    broadcaster_name: str
    broadcaster_language: str
    tags: list[str] | None
    game_id: str
    game_name: str
    title: str
    delay: int
    content_classification_labels: list[str] | None = None
    is_branded_content: bool = False
    viewer_count: int = 0
    live: bool = False
    render: RenderOpts = Field(default_factory=lambda: RenderOpts(markup=False), exclude=True)
    playable: bool = False

    @property
    def name(self) -> str:
        return self.broadcaster_name

    @property
    def local(self) -> bool:
        return False

    @property
    def user_id(self) -> str:
        return self.broadcaster_id

    def __str__(self) -> str:
        user = self._span(
            self.name,
            weight=PangoMarkup.Weight.BOLD,
            size=PangoMarkup.Size.LARGE,
        )
        offline = self._span(
            'Offline',
            foreground=ColorName.LIGHT_GREY.hex,
            fg_ansi=ColorName.LIGHT_GREY,
            size=PangoMarkup.Size.X_LARGE,
            sub=True,
            alpha='45%',
        )
        return f'{user} {self.offline_icon} {offline}'

    @property
    def url(self) -> str:
        return str(TWITCH_API_BASE_URL.join(self.broadcaster_name))

    @property
    def category(self) -> str:
        return self._span(
            fmt.sanitize(self.game_name),
            size=PangoMarkup.Size.LARGE,
        )

    @property
    def offline_icon(self) -> str:
        return self._span(
            LIVE_ICON,
            foreground=ColorName.GREY.hex,
            fg_ansi=ColorName.GREY,
            size=PangoMarkup.Size.LARGE,
            alpha='50%',
        )

    @property
    def chat(self) -> str:
        return str(TWITCH_CHAT_BASE_URL.join(f'{self.broadcaster_login}/chat'))


class FollowedChannel(BaseModel, Renderable):
    model_config = ConfigDict(extra='ignore')

    broadcaster_id: str
    broadcaster_login: str
    broadcaster_name: str
    followed_at: str
    viewer_count: int = 0
    live: bool = False
    render: RenderOpts = Field(default_factory=lambda: RenderOpts(markup=False), exclude=True)
    playable: bool = False

    def __hash__(self) -> int:
        return hash((self.user_id, self.name))

    @property
    def user_id(self) -> str:
        return self.broadcaster_id

    @property
    def local(self) -> bool:
        return False

    @property
    def name(self) -> str:
        return str(self)

    @property
    def offline_icon(self) -> str:
        return self._span(
            LIVE_ICON,
            foreground=ColorName.GREY.hex,
            fg_ansi=ColorName.GREY,
            size=PangoMarkup.Size.LARGE,
            alpha='50%',
        )

    def __str__(self) -> str:
        return self.broadcaster_name

    @property
    def url(self) -> str:
        return str(TWITCH_STREAM_BASE_URL.join(self.broadcaster_name))

    @property
    def chat(self) -> str:
        return str(TWITCH_CHAT_BASE_URL.join(f'{self.broadcaster_login}/chat'))


class Channel(BaseModel, Renderable):
    model_config = ConfigDict(extra='ignore')

    broadcaster_language: str
    broadcaster_login: str
    display_name: str
    game_id: str
    game_name: str
    id: str
    is_live: bool
    started_at: str
    tag_ids: list[str]
    tags: list[str]
    thumbnail_url: str
    title: str
    render: RenderOpts = Field(default_factory=lambda: RenderOpts(markup=False), exclude=True)

    @property
    def user_id(self) -> str:
        return self.id

    @property
    def local(self) -> bool:
        return False

    @property
    def name(self) -> str:
        return self.display_name

    @property
    def playable(self) -> bool:
        return self.is_live

    @property
    def live(self) -> bool:
        return self.is_live

    @property
    def offline_icon(self) -> str:
        return self._span(
            LIVE_ICON,
            foreground=ColorName.GREY.hex,
            fg_ansi=ColorName.GREY,
            size=PangoMarkup.Size.LARGE,
            alpha='50%',
        )

    @property
    def offline_str(self) -> str:
        return self._span(
            'offline',
            foreground=ColorName.GREY.hex,
            fg_ansi=ColorName.GREY,
            size=PangoMarkup.Size.X_LARGE,
            sub=True,
            alpha='45%',
        )

    @property
    def online_icon(self) -> str:
        return self._span(
            LIVE_ICON,
            foreground=ColorName.RED.hex,
            fg_ansi=ColorName.RED,
            size=PangoMarkup.Size.LARGE,
            alpha='100%',
        )

    @property
    def online_str(self) -> str:
        return self._span(
            'online',
            foreground=ColorName.RED.hex,
            fg_ansi=ColorName.RED,
            size=PangoMarkup.Size.X_LARGE,
            sub=True,
            alpha='100%',
        )

    @property
    def icon(self) -> str:
        return self.online_icon if self.is_live else self.offline_icon

    @property
    def status(self) -> str:
        return self.online_str if self.is_live else self.offline_str

    def category(self) -> str:
        foreground = ColorName.YELLOW.hex if self.is_live else ColorName.GREY.hex
        fg_ansi = ColorName.YELLOW if self.is_live else ColorName.WHITE

        return self._span(
            fmt.sanitize(self.game_name),
            foreground=foreground,
            fg_ansi=fg_ansi,
            size=PangoMarkup.Size.X_LARGE,
            sub=True,
        )

    @property
    def url(self) -> str:
        return str(TWITCH_STREAM_BASE_URL.join(self.broadcaster_login))

    def __str__(self) -> str:
        name = self._span(
            self.display_name,
            fg_ansi=ColorName.GREEN if self.is_live else ColorName.WHITE,
            weight=PangoMarkup.Weight.BOLD,
            size=PangoMarkup.Size.LARGE,
        )
        return f'{name} {self.icon} {self.status} {self.category()}'


class ChannelInfo(BaseModel, Renderable):
    model_config = ConfigDict(extra='ignore')

    broadcaster_id: str
    broadcaster_name: str
    broadcaster_login: str
    followed_at: str
    live: bool = False
    render: RenderOpts = Field(default_factory=lambda: RenderOpts(markup=False), exclude=True)
    playable: bool = False

    def __hash__(self) -> int:
        return hash((self.user_id, self.name))

    @property
    def name(self) -> str:
        return self.broadcaster_name

    @property
    def local(self) -> bool:
        return False

    @property
    def user_id(self) -> str:
        return self.broadcaster_id

    @property
    def icon_off(self) -> str:
        return self._span(
            LIVE_ICON,
            foreground=ColorName.LIGHT_GREY.hex,
            fg_ansi=ColorName.LIGHT_GREY,
            size=PangoMarkup.Size.SMALL,
            alpha='50%',
        )

    @property
    def offline(self) -> str:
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
            self.name,
            weight=PangoMarkup.Weight.BOLD,
            fg_ansi=ColorName.WHITE,
            size=PangoMarkup.Size.LARGE,
        )
        return f'{user} {self.icon_off} {self.offline}'
