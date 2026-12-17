# twitch/options.py

from __future__ import annotations

import secrets
import string
from dataclasses import dataclass
from dataclasses import fields
from dataclasses import is_dataclass
from datetime import UTC
from datetime import datetime
from enum import Enum
from enum import StrEnum
from enum import auto
from pathlib import Path
from typing import TYPE_CHECKING
from typing import Any

from pyselector.colors import ColorName
from pyselector.markup import PangoMarkup
from pyselector.markup import PangoSpan

from twitch import models
from twitch.api_test import FIXTURES
from twitch.models import EXCLUDED_FIELDS

if TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Collection
    from collections.abc import Mapping


class MenuNavigation(Enum):
    BACK = auto()


MenuResult = int | MenuNavigation


class StreamAction(StrEnum):
    PLAY = 'play'
    CLIPS = 'clips'
    VIDEOS = 'videos'
    INFO = 'info'
    CHAT = 'chat'
    FOLLOW = 'follow'
    UNFOLLOW = 'unfollow'
    GAME = 'game'
    QUIT = 'quit'
    OPEN = 'open'
    BACK = 'back'


class MediaAction(StrEnum):
    CLIPS = 'clips'
    VIDEOS = 'videos'
    INFO = 'info'


class BrowseAction(StrEnum):
    STREAMS = 'streams'
    CHANNELS = 'channels'
    CHANNELS_AND_STREAMS = 'channels_streams'
    GAMES = 'games'
    TOP_STREAMS = 'top_streams'
    TOP_GAMES = 'top_games'
    QUERY_CHANNEL = 'search_channel'
    QUERY_GAME = 'search_game'
    LOCAL_CHANNELS = 'local_channels'
    ACCOUNT = 'account'


class AccountAction(StrEnum):
    CONNECT = 'connect'
    DISCONNECT = 'disconnect'
    SWITCH = 'change'
    SHOW = 'show'
    BACK = 'back'


class DevAction(StrEnum):
    SEP = '-------'
    SAVE_JSON = 'save-as-json'
    SAVE_JSON_DATE = 'save-as-json-with-date'
    PRINT_JSON = 'print-as-json'
    PRINT_TYPE = 'print-type'

    @property
    def display(self) -> tuple[str, str, ColorName]:
        return {
            self.SEP: ('-', '---------', ColorName.DARK_CYAN),
            self.SAVE_JSON: ('↓', 'SAVE JSON', ColorName.DARK_CYAN),
            self.SAVE_JSON_DATE: ('↓', 'SAVE JSON + DATE', ColorName.DARK_CYAN),
            self.PRINT_JSON: ('≡', 'PRINT JSON', ColorName.GREEN),
            self.PRINT_TYPE: ('≡', 'PRINT TYPE', ColorName.GREEN),
        }[self]


@dataclass(frozen=True, slots=True)
class MenuOption:
    action: StreamAction | BrowseAction | AccountAction | DevAction
    label: str
    description: str
    label_color: ColorName = ColorName.CYAN
    desc_color: ColorName = ColorName.DARK_MAGENTA


STREAM_OPTIONS = (
    MenuOption(StreamAction.PLAY, 'Play', 'play stream with mpv'),
    MenuOption(StreamAction.GAME, 'Game', 'browse streams from this game'),
    MenuOption(StreamAction.CLIPS, 'Clips', 'browse clips from this channel'),
    MenuOption(StreamAction.VIDEOS, 'Videos', 'browse videos from this channel'),
    MenuOption(StreamAction.INFO, 'Info', 'show stream and channel details'),
    MenuOption(StreamAction.FOLLOW, 'Follow', 'save channel to local list', ColorName.GREEN),
    MenuOption(StreamAction.UNFOLLOW, 'Unfollow', 'remove channel from local list', ColorName.DARK_RED),
    MenuOption(StreamAction.OPEN, 'Open', 'open channel page in browser', ColorName.DARK_CYAN),
    MenuOption(StreamAction.CHAT, 'Chat', 'open channel chat in browser', ColorName.DARK_CYAN),
    MenuOption(StreamAction.BACK, 'Back', 'return to the previous menu', ColorName.LIGHT_GREY),
    MenuOption(StreamAction.QUIT, 'Quit', 'exit app', ColorName.LIGHT_GREY),
)


BROWSE_OPTIONS = (
    MenuOption(BrowseAction.STREAMS, 'Followed Streams', 'show live streams from followed channels'),
    MenuOption(BrowseAction.GAMES, 'Followed Games', 'show games with their live streams'),
    MenuOption(BrowseAction.CHANNELS, 'Followed Channels', 'show all channels you follow'),
    MenuOption(BrowseAction.CHANNELS_AND_STREAMS, 'Channels and Streams', 'show channels with their live status'),
    MenuOption(BrowseAction.LOCAL_CHANNELS, 'Local Channels', 'show channels saved locally'),
    MenuOption(BrowseAction.TOP_STREAMS, 'Top Streams', 'show popular live streams'),
    MenuOption(BrowseAction.TOP_GAMES, 'Top Games', 'show popular games'),
    MenuOption(BrowseAction.QUERY_CHANNEL, 'Search Channel', 'find channels by name'),
    MenuOption(BrowseAction.QUERY_GAME, 'Search Game', 'find games and categories'),
    MenuOption(BrowseAction.ACCOUNT, 'Twitch Account', 'Twitch account'),
)


ACCOUNT_OPTIONS = (
    MenuOption(AccountAction.SHOW, 'Information', 'view connected account and authorization details'),
    MenuOption(AccountAction.CONNECT, 'Add Account', 'authorize a Twitch account', ColorName.GREEN),
    MenuOption(AccountAction.DISCONNECT, 'Disconnect', 'remove your saved account authorization', ColorName.RED),
    MenuOption(AccountAction.SWITCH, 'Switch', 'switch to other account', ColorName.DARK_CYAN),
    MenuOption(AccountAction.BACK, 'Back', 'return to the previous menu', ColorName.LIGHT_GREY),
)

DEV_OPTIONS = (
    MenuOption(DevAction.SEP, DevAction.SEP, '', ColorName.GREY),
    MenuOption(DevAction.PRINT_JSON, 'Print', 'print as JSON', ColorName.DARK_YELLOW),
    MenuOption(DevAction.PRINT_TYPE, 'TYPE', 'print type', ColorName.DARK_YELLOW),
    MenuOption(DevAction.SAVE_JSON, 'JSON', 'save as JSON', ColorName.DARK_YELLOW),
    MenuOption(DevAction.SAVE_JSON_DATE, 'JSON', 'save as JSON with date', ColorName.DARK_YELLOW),
)


def format_option(opt: MenuOption, *, padding: int = 8, markup: bool = False, ansi: bool = False) -> str:
    label = PangoSpan(
        f'{opt.label:<{padding}}',
        weight=PangoMarkup.Weight.BOLD,
        foreground=opt.label_color.hex,
        fg_ansi=opt.label_color,
        markup=markup,
        ansi=ansi,
    )

    description = PangoSpan(
        opt.description,
        foreground=opt.desc_color.hex,
        fg_ansi=opt.desc_color,
        markup=markup,
        ansi=ansi,
    )

    return f'  {label}  {description}'


class FollowAction(StrEnum):
    FOLLOW = 'FOLLOW'
    UNFOLLOW = 'UNFOLLOW'


@dataclass(frozen=True, slots=True)
class FollowMenuOption:
    action: FollowAction
    markup: bool
    ansi: bool

    def __str__(self) -> str:
        symbol, color = {
            FollowAction.FOLLOW: ('+', ColorName.GREEN),
            FollowAction.UNFOLLOW: ('-', ColorName.RED),
        }[self.action]

        icon = PangoSpan(
            symbol,
            foreground=color.hex,
            fg_ansi=color,
            weight=PangoMarkup.Weight.BOLD,
            size=PangoMarkup.Size.LARGE,
            markup=self.markup,
            ansi=self.ansi,
        )
        label = PangoSpan(
            self.action.value,
            foreground=color.hex,
            fg_ansi=color,
            weight=PangoMarkup.Weight.BOLD,
            size=PangoMarkup.Size.LARGE,
            markup=self.markup,
            ansi=self.ansi,
        )
        return f'{icon} {label}'


@dataclass(frozen=True, slots=True)
class DevOption:
    action: DevAction
    markup: bool
    ansi: bool

    def __str__(self) -> str:
        symbol, label, color = self.action.display

        dev = PangoSpan(
            'DEV',
            foreground=ColorName.YELLOW.hex,
            fg_ansi=ColorName.YELLOW,
            weight=PangoMarkup.Weight.BOLD,
            size=PangoMarkup.Size.LARGE,
            markup=self.markup,
            ansi=self.ansi,
        )
        icon = PangoSpan(
            symbol,
            foreground=color.hex,
            fg_ansi=color,
            weight=PangoMarkup.Weight.BOLD,
            size=PangoMarkup.Size.LARGE,
            markup=self.markup,
            ansi=self.ansi,
        )
        action = PangoSpan(
            label,
            foreground=color.hex,
            fg_ansi=color,
            weight=PangoMarkup.Weight.BOLD,
            size=PangoMarkup.Size.LARGE,
            markup=self.markup,
            ansi=self.ansi,
        )
        return f'{dev} {icon} {action}'


def random_string(length: int) -> str:
    chars = string.ascii_letters + string.digits
    return ''.join(secrets.choice(chars) for _ in range(length))


def ensure_json(path: Path) -> Path:
    return path if path.suffix.lower() == '.json' else path.with_suffix('.json')


class Dev(dict[str, DevOption]):
    """Dev entries that can be merged into any menu's items."""

    def __init__(self, markup: bool, ansi: bool) -> None:
        super().__init__({f'dev:{a}': DevOption(a, markup, ansi) for a in DevAction})

    @staticmethod
    def run(action: DevAction, items: Mapping[str, Any]) -> None:
        text = models.to_json(items, exclude=DevOption)
        match action:
            case DevAction.SAVE_JSON:
                name = ask_filename()
                filename = FIXTURES / name
                filename = ensure_json(filename)

                filename.parent.mkdir(parents=True, exist_ok=True)
                filename.write_text(text, encoding='utf-8')
                print('saved at:', filename)  # noqa: T201
            case DevAction.SAVE_JSON_DATE:
                name = ask_filename()
                filename = FIXTURES / f'{datetime.now(UTC):%Y-%m-%d}_{name}_{random_string(8)}.json'

                filename.parent.mkdir(parents=True, exist_ok=True)
                filename.write_text(text, encoding='utf-8')
                print('saved at:', filename)  # noqa: T201
            case DevAction.PRINT_JSON:
                print(text)  # noqa: T201
            case DevAction.PRINT_TYPE:
                for key, value in items.items():
                    print(f'{key:<22}: {type(value).__module__}.{type(value).__qualname__}')  # noqa: T201


def ask_filename() -> Path:
    filename = input('filename (no ext): ').strip()
    if not filename:
        err = 'filename cannot be empty'
        raise ValueError(err)
    return Path(filename.replace(' ', '-'))


def dataclass_to_menu_options(
    instance: Any,
    action: StreamAction | BrowseAction | AccountAction,
    labels: Mapping[str, str] | None = None,
    exclude: Collection[str] = EXCLUDED_FIELDS,
    formatter: Callable[[Any], str] = str,
) -> dict[str, MenuOption]:
    if not is_dataclass(instance) or isinstance(instance, type):
        err = 'expected a dataclass instance'
        raise TypeError(err)

    labels = labels or {}

    return {
        f.name: MenuOption(
            action=action,
            label=labels.get(f.name, f.name.replace('_', ' ').capitalize()),
            description=formatter(getattr(instance, f.name)),
        )
        for f in fields(instance)
        if f.name not in exclude
    }
