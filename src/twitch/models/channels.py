# twitch/models/channels.py

from __future__ import annotations

from pydantic.dataclasses import dataclass
from pyselector.colors import ColorName
from pyselector.markup import PangoMarkup
from pyselector.markup import PangoSpan

from twitch import fmt
from twitch.api import TWITCH_API_BASE_URL
from twitch.api import TWITCH_CHAT_BASE_URL
from twitch.api import TWITCH_STREAM_BASE_URL
from twitch.constants import LIVE_ICON


@dataclass
class FollowedChannelInfo:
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
    markup: bool = True
    playable: bool = False
    ansi: bool = False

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
        user = PangoSpan(
            self.name,
            weight=PangoMarkup.Weight.BOLD,
            size=PangoMarkup.Size.LARGE,
            markup=self.markup,
        )
        offline = PangoSpan(
            'Offline',
            foreground=ColorName.GREY.hex,
            fg_ansi=ColorName.GREY,
            size=PangoMarkup.Size.X_LARGE,
            sub=True,
            alpha='45%',
            markup=self.markup,
            ansi=self.ansi,
        )
        return f'{user} {self.offline_icon} {offline}'

    @property
    def url(self) -> str:
        return str(TWITCH_API_BASE_URL.join(self.broadcaster_name))

    @property
    def category(self) -> str:
        game = fmt.sanitize(self.game_name)
        return str(PangoSpan(game, size=PangoMarkup.Size.LARGE, markup=self.markup))

    @property
    def offline_icon(self) -> str:
        return str(
            PangoSpan(
                LIVE_ICON,
                foreground=ColorName.GREY.hex,
                fg_ansi=ColorName.GREY,
                size=PangoMarkup.Size.LARGE,
                alpha='50%',
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    @property
    def chat(self) -> str:
        return str(TWITCH_CHAT_BASE_URL.join(f'{self.broadcaster_login}/chat'))


@dataclass
class FollowedChannel:
    broadcaster_id: str
    broadcaster_login: str
    broadcaster_name: str
    followed_at: str
    viewer_count: int = 0
    live: bool = False
    markup: bool = True
    playable: bool = False
    ansi: bool = False

    def __hash__(self):
        return hash((self.user_id, self.name))

    @property
    def user_id(self) -> str:
        return self.broadcaster_id

    @property
    def local(self) -> bool:
        return False

    @property
    def name(self) -> str:
        return self.__str__()

    @property
    def offline_icon(self) -> str:
        return str(
            PangoSpan(
                LIVE_ICON,
                foreground=ColorName.GREY.hex,
                fg_ansi=ColorName.GREY,
                size=PangoMarkup.Size.LARGE,
                alpha='50%',
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    def __str__(self) -> str:
        return self.broadcaster_name

    @property
    def url(self) -> str:
        return str(TWITCH_STREAM_BASE_URL.join(self.broadcaster_name))

    @property
    def chat(self) -> str:
        return str(TWITCH_CHAT_BASE_URL.join(self.broadcaster_login))


@dataclass
class Channel:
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
    markup: bool = True
    ansi: bool = False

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
        return str(
            PangoSpan(
                LIVE_ICON,
                foreground=ColorName.GREY.hex,
                fg_ansi=ColorName.GREY,
                size=PangoMarkup.Size.LARGE,
                alpha='50%',
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    @property
    def offline_str(self) -> str:
        return str(
            PangoSpan(
                'offline',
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
    def online_icon(self) -> str:
        return str(
            PangoSpan(
                LIVE_ICON,
                foreground=ColorName.RED.hex,
                fg_ansi=ColorName.RED,
                size=PangoMarkup.Size.LARGE,
                alpha='100%',
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    @property
    def online_str(self) -> str:
        return str(
            PangoSpan(
                'online',
                foreground=ColorName.RED.hex,
                fg_ansi=ColorName.RED,
                size=PangoMarkup.Size.X_LARGE,
                sub=True,
                alpha='100%',
                markup=self.markup,
                ansi=self.ansi,
            )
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
        game = fmt.sanitize(self.game_name)
        return str(
            PangoSpan(
                game,
                foreground=foreground,
                fg_ansi=fg_ansi,
                size=PangoMarkup.Size.X_LARGE,
                sub=True,
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    @property
    def url(self) -> str:
        return str(TWITCH_STREAM_BASE_URL.join(self.broadcaster_login))

    def __str__(self) -> str:
        name = PangoSpan(
            self.display_name,
            fg_ansi=ColorName.GREEN if self.is_live else ColorName.WHITE,
            weight=PangoMarkup.Weight.BOLD,
            size=PangoMarkup.Size.LARGE,
            markup=self.markup,
            ansi=self.ansi,
        )
        return f'{name} {self.icon} {self.status} {self.category()}'


@dataclass
class ChannelInfo:
    broadcaster_id: str
    broadcaster_name: str
    broadcaster_login: str
    followed_at: str
    live: bool = False
    markup: bool = True
    playable: bool = False
    ansi: bool = False

    def __hash__(self):
        return hash((self.user_id, self.name))

    @property
    def name(self) -> str:
        return self.broadcaster_name

    @property
    def local(self) -> bool:
        return False

    @property
    def icon_off(self) -> PangoSpan:
        return PangoSpan(
            LIVE_ICON,
            foreground=ColorName.GREY.hex,
            fg_ansi=ColorName.GREY,
            size=PangoMarkup.Size.SMALL,
            alpha='50%',
            markup=self.markup,
            ansi=self.ansi,
        )

    @property
    def user_id(self) -> str:
        return self.broadcaster_id

    @property
    def offline(self) -> str:
        return str(
            PangoSpan(
                'offline',
                font_variant=PangoMarkup.FontVariant.ALL_SMALL_CAPS,
                weight=PangoMarkup.Weight.BOLD,
                foreground=ColorName.GREY.hex,
                fg_ansi=ColorName.GREY,
                size=PangoMarkup.Size.MEDIUM,
                alpha='85%',
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    def __str__(self) -> str:
        user = PangoSpan(
            self.name,
            weight=PangoMarkup.Weight.BOLD,
            fg_ansi=ColorName.WHITE,
            size=PangoMarkup.Size.LARGE,
            markup=self.markup,
            ansi=self.ansi,
        )
        return f'{user} {self.icon_off} {self.offline}'
