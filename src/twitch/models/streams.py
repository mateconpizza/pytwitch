# streams.py

from __future__ import annotations

from pydantic.dataclasses import dataclass
from pyselector.colors import ColorName
from pyselector.markup import PangoMarkup
from pyselector.markup import PangoSpan

from twitch import fmt
from twitch.api import TWITCH_CHAT_BASE_URL
from twitch.api import TWITCH_STREAM_BASE_URL
from twitch.constants import LIVE_ICON
from twitch.constants import TITLE_MAX_LENGTH


@dataclass
class FollowedStream:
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
    live: bool = True
    markup: bool = True
    playable: bool = True
    ansi: bool = False
    local: bool = False

    def __hash__(self):
        return hash((self.id, self.name))

    @property
    def name(self) -> str:
        return self.user_name

    @property
    def title_str(self) -> str:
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
    def live_since(self) -> str:
        since = fmt.calculate_live_time(self.started_at)
        return str(
            PangoSpan(
                f'({since})',
                sub=True,
                foreground=ColorName.GREY.hex,
                fg_ansi=ColorName.GREY,
                size=PangoMarkup.Size.X_LARGE,
                style=PangoMarkup.FontStyle.ITALIC,
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    @property
    def live_icon(self) -> str:
        return str(
            PangoSpan(
                LIVE_ICON,
                foreground=ColorName.RED.hex,
                fg_ansi=ColorName.RED,
                size=PangoMarkup.FontSize.LARGE,
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    @property
    def viewers_fmt(self) -> str:
        viewers = fmt.number(self.viewer_count)
        return str(
            PangoSpan(
                viewers,
                size=PangoMarkup.FontSize.MEDIUM,
                weight=PangoMarkup.FontWeight.BOLD,
                foreground=ColorName.RED.hex,
                fg_ansi=ColorName.RED,
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    @property
    def url(self) -> str:
        return str(TWITCH_STREAM_BASE_URL.join(self.user_login))

    @property
    def category(self) -> str:
        game = fmt.sanitize(self.game_name) if self.markup else self.game_name
        return str(
            PangoSpan(
                game,
                foreground=ColorName.YELLOW.hex,
                fg_ansi=ColorName.YELLOW,
                weight=PangoMarkup.Weight.BOLD,
                size=PangoMarkup.Size.MEDIUM,
                font_variant=PangoMarkup.FontVariant.ALL_SMALL_CAPS,
                markup=self.markup,
                ansi=self.ansi,
            )
        )

    @property
    def chat(self) -> str:
        return str(TWITCH_CHAT_BASE_URL.join(f'{self.user_login}/chat'))

    def __str__(self) -> str:
        user = str(
            PangoSpan(
                self.name,
                weight=PangoMarkup.Weight.BOLD,
                foreground=ColorName.CYAN.hex,
                fg_ansi=ColorName.CYAN,
                size=PangoMarkup.Size.LARGE,
                markup=self.markup,
                ansi=self.ansi,
            )
        )
        output = f'{user} {self.live_icon} {self.viewers_fmt} '
        output += f'{self.title_str} {self.live_since} {self.category}'
        return output
